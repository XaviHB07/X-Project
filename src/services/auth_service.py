"""Autenticación de cuentas y autorización de cursos asignados."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, func, select, update

from src import settings
from sqlalchemy.orm import Session

from src.repositories.sqlalchemy.models import (
    AcademicCycleORM,
    AuthSessionORM,
    TrustedDeviceORM,
    ClassSessionORM,
    CourseORM,
    DecisionRunORM,
    RoleORM,
    StudentParticipationORM,
    StudentORM,
    TeacherCourseORM,
    UserORM,
)

SessionFactory = Callable[[], Session]
SESSION_TTL = timedelta(hours=12)
ROLE_ADMIN = "administrador"
ROLE_TEACHER = "docente"
ROLE_STUDENT = "estudiante"
# Hash de una clave aleatoria descartada: iguala el trabajo cuando el usuario no existe.
_DUMMY_HASH = "$argon2id$v=19$m=19456,t=2,p=1$TG9ib0Zlcm96RmljdGljaW8$0000000000000000000000000000000000000000000"


@dataclass(frozen=True)
class AuthenticatedUser:
    id: int
    username: str
    full_name: str
    role: str
    must_change_password: bool


# REN-03: el hash es la operación más costosa (unos 80 ms de CPU). Se limita
# cuántos se calculan a la vez para que, con poca CPU, una ráfaga de ingresos
# no deje sin turno al resto de peticiones. No se reduce el costo del hash.
_HASH_SLOTS = threading.BoundedSemaphore(settings.hash_concurrency())


class WrongCurrentPasswordError(Exception):
    """La contraseña actual indicada no es correcta (SEG-06)."""


class WeakPasswordError(ValueError):
    """La contraseña nueva no cumple la política (SEG-06)."""


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres.")
    return _hash_password(password)


def hash_initial_student_password(student_code: str) -> str:
    """Hash de la clave inicial basada en código, que puede tener menos de 8 caracteres."""
    if not student_code:
        raise ValueError("El código del estudiante no puede estar vacío.")
    return _hash_password(student_code)


class TemporaryPasswordExpiredError(Exception):
    """La clave temporal es correcta pero ya venció (SEG-01)."""


def _temp_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=settings.temp_password_hours())


TEMP_PASSWORD_LENGTH = 11


def new_temporary_password() -> str:
    """`TEMP_PASSWORD_LENGTH` caracteres (64 bits). `change_password` impide
    conservarla como clave definitiva."""
    return secrets.token_urlsafe(8)


def new_initial_password(username: str, role: str = ROLE_STUDENT) -> tuple[str, Optional[datetime]]:
    """Clave inicial de una cuenta nueva y su vencimiento (SEG-01, H-003).
    La política de cada rol se define en `settings.initial_password_policy`."""
    if settings.initial_password_policy(role) == "username":
        return username, None
    return new_temporary_password(), _temp_expiry()


def hash_temporary_password(password: str) -> str:
    """Hash de una clave temporal, que puede tener menos de 8 caracteres."""
    if not password:
        raise ValueError("La clave temporal no puede estar vacía.")
    return _hash_password(password)


# REN-07 (H-013): Argon2id con la configuración recomendada por OWASP
# (19 MiB, 2 pasadas, 1 hilo). Es más resistente a ataques con GPU que el
# PBKDF2 de 310 000 iteraciones que se usaba y cuesta unas 5 veces menos CPU.
_ARGON2 = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)


def _hash_password(password: str) -> str:
    with _HASH_SLOTS:
        return _ARGON2.hash(password)


def needs_rehash(encoded: str) -> bool:
    """¿El hash usa el algoritmo anterior u otros parámetros?"""
    if not encoded.startswith("$argon2id$"):
        return True
    return _ARGON2.check_needs_rehash(encoded)


def verify_password(password: str, encoded: str) -> bool:
    if encoded.startswith("$argon2"):
        try:
            with _HASH_SLOTS:
                return _ARGON2.verify(encoded, password)
        except (VerificationError, InvalidHashError):
            return False
    # Cuentas anteriores: PBKDF2. Se actualizan en su siguiente ingreso.
    try:
        algorithm, iterations_raw, salt_raw, digest_raw = encoded.split("$")
        iterations = int(iterations_raw)
        salt = base64.b64decode(salt_raw, validate=True)
        expected = base64.b64decode(digest_raw, validate=True)
        if algorithm != "pbkdf2_sha256" or not 100_000 <= iterations <= 1_000_000:
            return False
    except (ValueError, TypeError):
        return False
    with _HASH_SLOTS:
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def _teacher_names(
    last_names: Optional[str], first_names: Optional[str], full_name: Optional[str]
) -> tuple[Optional[str], Optional[str], str]:
    """HU-A8: apellidos y nombres por separado. Si llegan, el nombre para
    mostrar se arma como "Nombres Apellidos"; si no (clientes anteriores),
    se conserva el nombre completo recibido."""
    last_names = " ".join((last_names or "").split()) or None
    first_names = " ".join((first_names or "").split()) or None
    if last_names or first_names:
        if not (last_names and first_names):
            raise ValueError("Ingresa apellidos y nombres del docente.")
        return last_names, first_names, f"{first_names} {last_names}"
    return None, None, " ".join((full_name or "").split())


class AuthService:
    def __init__(self, session_factory: SessionFactory):
        self._session_factory = session_factory
        self._auth_cache: dict = {}
        self._auth_cache_lock = threading.Lock()
        self._auth_epoch = 0

    # ------------------------------------------------------------------
    # Inicio de sesión
    # ------------------------------------------------------------------
    def login(
        self,
        username: str,
        password: str,
        device_token: Optional[str] = None,
        _retry: bool = True,
    ) -> tuple[str, AuthenticatedUser] | None:
        """Verifica la contraseña y abre una sesión.

        REN-03: la conexión a la base se libera antes de calcular el hash, de
        modo que una ráfaga de ingresos no retiene el pool de conexiones.
        """
        with self._session_factory() as session:
            row = session.execute(
                select(UserORM)
                .join(RoleORM)
                .where(UserORM.username == username, UserORM.active.is_(True))
            ).scalar_one_or_none()
            if row is None:
                row = session.execute(
                    select(UserORM)
                    .join(RoleORM)
                    .where(
                        func.lower(UserORM.email) == username.lower(),
                        UserORM.active.is_(True),
                    )
                ).scalar_one_or_none()
            snapshot = None if row is None else (
                row.id, row.password_hash, row.must_change_password, row.temp_password_expires_at,
                self._to_user(row),
            )
        if snapshot is None:
            verify_password(password, _DUMMY_HASH)
            return None
        user_id, password_hash, must_change, expires, user = snapshot
        if not verify_password(password, password_hash):
            return None
        if must_change and expires is not None:
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires <= datetime.now(timezone.utc):
                raise TemporaryPasswordExpiredError()

        upgraded = None
        if not must_change and needs_rehash(password_hash):
            upgraded = _hash_password(password)   # migración gradual de PBKDF2 a Argon2id

        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        with self._session_factory() as session:
            # El hash se calculó sin conexión: si entre tanto la clave cambió o
            # la cuenta se dio de baja, no se abre una sesión con lo anterior.
            current = session.execute(
                select(UserORM.password_hash, UserORM.active)
                .where(UserORM.id == user_id).with_for_update()
            ).first()
            changed = current is None or not current.active or current.password_hash != password_hash
            if changed:
                session.rollback()     # libera el bloqueo y la conexión
                # Una migración simultánea del hash también lo cambia: se repite una vez.
                return self.login(username, password, device_token, _retry=False) if _retry else None
            if upgraded is not None:
                session.execute(update(UserORM).where(UserORM.id == user_id).values(password_hash=upgraded))
            # SEG-08: depuración de sesiones vencidas y tope de sesiones.
            session.execute(delete(AuthSessionORM).where(AuthSessionORM.expires_at <= now))
            keep = settings.session_max_per_user() - 1
            old = session.execute(
                select(AuthSessionORM.token_hash)
                .where(AuthSessionORM.user_id == user_id)
                .order_by(AuthSessionORM.created_at.desc())
                .offset(keep)
            ).scalars().all()
            if old:
                session.execute(delete(AuthSessionORM).where(AuthSessionORM.token_hash.in_(old)))
                for token_hash in old:
                    self._cache_drop(token_hash)
            session.add(
                AuthSessionORM(
                    token_hash=self._hash_token(token),
                    user_id=user_id,
                    expires_at=now + SESSION_TTL,
                    last_seen_at=now,
                )
            )
            if device_token and not self.is_trusted_device(user_id, device_token, session):
                session.add(TrustedDeviceORM(device_hash=self._hash_token(device_token), user_id=user_id))
            session.commit()
        return token, user

    def user_id_for_login(self, username: str) -> Optional[int]:
        """Identificador de la cuenta para una credencial de ingreso (usuario o
        correo), sin revelar nada al cliente. Lo usa el límite de intentos."""
        with self._session_factory() as session:
            found = session.execute(
                select(UserORM.id).where(UserORM.username == username)
            ).scalar_one_or_none()
            if found is None:
                found = session.execute(
                    select(UserORM.id).where(func.lower(UserORM.email) == username.lower())
                ).scalars().first()
            return found

    def is_trusted_device(self, user_id: Optional[int], device_token: Optional[str],
                          session: Optional[Session] = None) -> bool:
        if not user_id or not device_token:
            return False
        try:
            device_hash = self._hash_token(device_token)
        except UnicodeEncodeError:
            return False
        query = select(TrustedDeviceORM.user_id).where(
            TrustedDeviceORM.device_hash == device_hash, TrustedDeviceORM.user_id == user_id)
        if session is not None:
            return session.execute(query).first() is not None
        with self._session_factory() as own:
            return own.execute(query).first() is not None

    def create_teacher(
        self,
        username: Optional[str],
        full_name: Optional[str],
        dni: str,
        email: str,
        phone_number: Optional[str],
        course_ids: Optional[List[int]] = None,
        last_names: Optional[str] = None,
        first_names: Optional[str] = None,
    ) -> tuple[dict, str]:
        """HU-A8 + HU-A4: registra al docente y crea su usuario.

        * El usuario es el DNI del docente, salvo que el Administrador indique
          otro explícitamente (cuentas anteriores al Sprint 6).
        * La contraseña inicial es igual al usuario (criterio de HU-A4); se
          guarda solo su hash y el docente debe cambiarla al primer ingreso.
        * Los cursos son opcionales: desde HU-C4 el docente registra los suyos.
        """
        dni = (dni or "").strip().upper()
        username = (username or "").strip() or dni
        last_names, first_names, full_name = _teacher_names(last_names, first_names, full_name)
        email = (email or "").strip()
        course_ids = list(course_ids or [])
        if not username or not full_name or not dni or not email:
            raise ValueError("DNI, apellidos, nombres y correo son obligatorios.")
        temporary_password, temp_expires = new_initial_password(username, ROLE_TEACHER)
        with self._session_factory() as session:
            if session.execute(
                select(UserORM.id).where(UserORM.username == username)
            ).scalar_one_or_none() is not None:
                raise ValueError("Ese nombre de usuario ya está registrado.")
            if session.execute(
                select(UserORM.id).where(func.lower(UserORM.email) == email.lower())
            ).scalar_one_or_none() is not None:
                raise ValueError("Ese correo ya está asociado a una cuenta.")
            if session.execute(
                select(UserORM.id).where(func.upper(UserORM.dni) == dni)
            ).scalar_one_or_none() is not None:
                raise ValueError("Ese DNI/identificador ya está asociado a una cuenta.")
            self._validate_course_ids(session, course_ids)
            teacher_role_id = session.execute(
                select(RoleORM.id).where(RoleORM.name == ROLE_TEACHER)
            ).scalar_one()
            teacher = UserORM(
                username=username,
                full_name=full_name,
                last_names=last_names,
                first_names=first_names,
                dni=dni,
                email=email,
                phone_number=phone_number.strip() if phone_number and phone_number.strip() else None,
                password_hash=hash_temporary_password(temporary_password),
                must_change_password=True,
                temp_password_expires_at=temp_expires,
                role_id=teacher_role_id,
            )
            teacher.course_assignments = [
                TeacherCourseORM(course_id=course_id) for course_id in course_ids
            ]
            session.add(teacher)
            session.commit()
            return self._teacher_response(teacher), temporary_password

    def create_student(self, username: str, full_name: str, email: str) -> tuple[dict, str]:
        username = username.strip()
        full_name = " ".join(full_name.split())
        email = email.strip().lower()
        if not username or not full_name or not email:
            raise ValueError("Código, nombre y correo son obligatorios.")
        temporary_password, temp_expires = new_initial_password(username)
        with self._session_factory() as session:
            if session.execute(
                select(UserORM.id).where(UserORM.username == username)
            ).scalar_one_or_none() is not None:
                raise ValueError("Ese código ya está asociado a una cuenta.")
            if session.execute(
                select(UserORM.id).where(func.lower(UserORM.email) == email)
            ).scalar_one_or_none() is not None:
                raise ValueError("Ese correo ya está asociado a una cuenta.")
            student_role_id = session.execute(
                select(RoleORM.id).where(RoleORM.name == ROLE_STUDENT)
            ).scalar_one()
            student = UserORM(
                username=username,
                full_name=full_name,
                email=email,
                password_hash=hash_temporary_password(temporary_password),
                must_change_password=True,
                temp_password_expires_at=temp_expires,
                role_id=student_role_id,
            )
            session.add(student)
            session.flush()
            session.execute(
                update(StudentORM)
                .where(func.lower(StudentORM.email) == email)
                .values(user_id=student.id)
            )
            session.commit()
            return self._student_response(session, student), temporary_password

    def provision_existing_student_accounts(self) -> int:
        """Crea y asocia cuentas para matrículas históricas que aún no tienen usuario.

        La contraseña inicial es el código de matrícula y se guarda únicamente
        como hash. Las cuentas nuevas deben cambiarla al iniciar sesión.
        """
        with self._session_factory() as session:
            student_role_id = session.execute(
                select(RoleORM.id).where(RoleORM.name == ROLE_STUDENT)
            ).scalar_one()
            students = session.execute(
                select(StudentORM)
                .where(StudentORM.user_id.is_(None))
                .order_by(StudentORM.id)
            ).scalars().all()
            if not students:
                return 0
            users = session.execute(
                select(UserORM).join(RoleORM)
            ).scalars().all()
            users_by_username = {user.username: user for user in users}
            users_by_email = {
                user.email.strip().lower(): user
                for user in users
                if user.email and user.email.strip()
            }
            provisioned = 0

            for student in students:
                username = student.external_ref.strip()
                if not username:
                    raise RuntimeError(
                        f"El estudiante {student.id} no tiene código para crear su cuenta."
                    )
                if len(username) > 120:
                    raise RuntimeError(
                        f"El código del estudiante {student.id} supera los 120 "
                        "caracteres permitidos para el usuario."
                    )
                email = student.email.strip().lower() if student.email else None
                email_user = users_by_email.get(email) if email else None
                username_user = users_by_username.get(username)
                if (
                    email_user is not None
                    and username_user is not None
                    and email_user.id != username_user.id
                ):
                    raise RuntimeError(
                        f"El correo y el código del estudiante {student.id} "
                        "pertenecen a cuentas diferentes."
                    )

                account = email_user or username_user
                if account is not None and account.role.name != ROLE_STUDENT:
                    raise RuntimeError(
                        f"El código del estudiante {student.id} ya pertenece "
                        "a una cuenta que no es de estudiante."
                    )
                if (
                    account is not None
                    and account.email
                    and email
                    and account.email.strip().lower() != email
                ):
                    raise RuntimeError(
                        f"El código del estudiante {student.id} ya está asociado "
                        "a otro correo."
                    )

                if account is None:
                    # Con la política `random` nadie conoce esta clave: el
                    # docente o el Administrador la entrega con un
                    # restablecimiento. Con `username` se conserva lo anterior.
                    initial_password, initial_expires = new_initial_password(username)
                    account = UserORM(
                        username=username,
                        full_name=student.display_name,
                        email=email,
                        password_hash=hash_temporary_password(initial_password),
                        must_change_password=True,
                        temp_password_expires_at=initial_expires,
                        role_id=student_role_id,
                    )
                    session.add(account)
                    session.flush()
                    provisioned += 1
                elif account.username != username:
                    conflicting_account = users_by_username.get(username)
                    if conflicting_account is not None and conflicting_account.id != account.id:
                        raise RuntimeError(
                            f"El código del estudiante {student.id} ya está "
                            "asociado a otra cuenta."
                        )
                    users_by_username.pop(account.username, None)
                    account.username = username
                    users_by_username[username] = account

                if account.email is None and email:
                    account.email = email
                    users_by_email[email] = account
                student.user_id = account.id

            session.commit()
            return provisioned

    def reset_student_password(self, student_id: int) -> str:
        temporary_password = new_temporary_password()
        with self._session_factory() as session:
            student = session.execute(
                select(UserORM)
                .join(RoleORM)
                .where(
                    UserORM.id == student_id,
                    RoleORM.name == ROLE_STUDENT,
                    UserORM.active.is_(True),
                )
            ).scalar_one_or_none()
            if student is None:
                raise LookupError(f"Estudiante {student_id} no encontrado.")
            student.password_hash = hash_temporary_password(temporary_password)
            student.must_change_password = True
            student.temp_password_expires_at = _temp_expiry()
            session.execute(delete(AuthSessionORM).where(AuthSessionORM.user_id == student_id))
            session.commit()
        self.invalidate_user(student_id)
        return temporary_password

    def students(self) -> list[dict]:
        with self._session_factory() as session:
            students = session.execute(
                select(UserORM).join(RoleORM).where(
                    RoleORM.name == ROLE_STUDENT, UserORM.active.is_(True)
                ).order_by(UserORM.full_name, UserORM.id)
            ).scalars().all()
            # REN-05: una consulta para todas las matrículas, no una por cuenta.
            courses: dict[int, list[int]] = {}
            for user_id, course_id in session.execute(
                select(StudentORM.user_id, StudentORM.course_id)
                .where(StudentORM.user_id.is_not(None), StudentORM.active.is_(True))
                .distinct()
                .order_by(StudentORM.course_id)
            ).all():
                courses.setdefault(user_id, []).append(course_id)
            result = []
            for student in students:
                course_ids = courses.get(student.id, [])
                result.append({
                    "id": student.id,
                    "username": student.username,
                    "full_name": student.full_name,
                    "email": student.email,
                    "role": ROLE_STUDENT,
                    "course_ids": list(course_ids),
                })
            return result

    def student_account_course_ids(self, account_user_id: int) -> set[int]:
        """Cursos con matrícula activa de una cuenta de estudiante (H-005)."""
        with self._session_factory() as session:
            return set(session.execute(
                select(StudentORM.course_id).where(
                    StudentORM.user_id == account_user_id, StudentORM.active.is_(True)
                )
            ).scalars().all())

    def student_courses(self, student_id: int) -> list[dict]:
        with self._session_factory() as session:
            rows = session.execute(
                select(CourseORM, AcademicCycleORM)
                .join(StudentORM, StudentORM.course_id == CourseORM.id)
                .outerjoin(AcademicCycleORM, AcademicCycleORM.id == CourseORM.cycle_id)
                .where(
                    StudentORM.user_id == student_id,
                    StudentORM.active.is_(True),
                )
                .distinct()
                .order_by(AcademicCycleORM.id, CourseORM.name, CourseORM.id)
            ).all()
            return [
                {
                    "course_id": course.id,
                    "course_name": course.name,
                    "cycle_id": cycle.id if cycle else None,
                    "cycle_name": cycle.name if cycle else None,
                    "cycle_starts_on": cycle.starts_on if cycle else None,
                }
                for course, cycle in rows
            ]

    def student_participation_history(self, student_user_id: int) -> list[dict]:
        """Historial propio; oculta el valor de notas no publicadas."""
        with self._session_factory() as session:
            rows = session.execute(
                select(
                    StudentParticipationORM,
                    StudentORM.course_id,
                    CourseORM.name,
                    ClassSessionORM.session_date,
                    ClassSessionORM.topic,
                )
                .join(
                    StudentORM,
                    StudentORM.id == StudentParticipationORM.student_id,
                )
                .join(
                    DecisionRunORM,
                    DecisionRunORM.id == StudentParticipationORM.decision_run_id,
                )
                .join(
                    ClassSessionORM,
                    ClassSessionORM.id == DecisionRunORM.class_session_id,
                )
                .join(CourseORM, CourseORM.id == StudentORM.course_id)
                .where(
                    StudentORM.user_id == student_user_id,
                    StudentORM.active.is_(True),
                    StudentParticipationORM.voided.is_(False),
                )
                .order_by(
                    StudentParticipationORM.created_at.desc(),
                    StudentParticipationORM.id.desc(),
                )
                .limit(200)
            ).all()
            return [
                {
                    "id": participation.id,
                    "course_id": course_id,
                    "course_name": course_name,
                    "session_date": session_date,
                    "topic": topic,
                    **(
                        {"score": participation.score}
                        if participation.grade_visible
                        else {}
                    ),
                    "grade_visible": participation.grade_visible,
                    "difficulty": participation.difficulty,
                    "present": participation.present,
                    "question": participation.question,
                    **(
                        {"comment": participation.comment}
                        if participation.grade_visible
                        else {}
                    ),
                    "created_at": participation.created_at,
                }
                for (
                    participation,
                    course_id,
                    course_name,
                    session_date,
                    topic,
                ) in rows
            ]

    def reset_teacher_password(self, teacher_id: int) -> str:
        temporary_password = new_temporary_password()
        with self._session_factory() as session:
            teacher = session.execute(
                select(UserORM)
                .join(RoleORM)
                .where(
                    UserORM.id == teacher_id,
                    RoleORM.name == ROLE_TEACHER,
                    UserORM.active.is_(True),
                )
            ).scalar_one_or_none()
            if teacher is None:
                raise LookupError(f"Docente {teacher_id} no encontrado.")
            teacher.password_hash = hash_temporary_password(temporary_password)
            teacher.must_change_password = True
            teacher.temp_password_expires_at = _temp_expiry()
            session.execute(
                delete(AuthSessionORM).where(AuthSessionORM.user_id == teacher_id)
            )
            session.commit()
        self.invalidate_user(teacher_id)
        return temporary_password

    def change_password(
        self,
        user_id: int,
        new_password: str,
        session_token: Optional[str],
        current_password: Optional[str] = None,
    ) -> AuthenticatedUser:
        """SEG-06: salvo en el cambio obligatorio del primer ingreso (la
        cuenta acaba de autenticarse con su clave temporal), se exige la
        contraseña vigente. La nueva no puede derivarse del usuario."""
        with self._session_factory() as session:
            user = session.get(UserORM, user_id)
            if user is None or not user.active:
                raise LookupError("La cuenta no existe o está inactiva.")
            current_hash, forced = user.password_hash, user.must_change_password
            identifiers = [user.username, user.dni or ""]
        if not forced:
            if not current_password or not verify_password(current_password, current_hash):
                raise WrongCurrentPasswordError()
        lowered = new_password.casefold()
        for identifier in identifiers:
            identifier = (identifier or "").strip().casefold()
            if len(identifier) >= 4 and identifier in lowered:
                raise WeakPasswordError(
                    "La contraseña no puede contener tu usuario, tu código ni tu DNI."
                )
        if current_password is not None and hmac.compare_digest(
            new_password.encode("utf-8"), current_password.encode("utf-8")
        ):
            raise WeakPasswordError("La contraseña nueva debe ser distinta de la actual.")
        # En el primer ingreso no se envía la clave actual. Solo se calcula el
        # hash si la nueva tiene el largo de una temporal; la clave inicial igual
        # al código ya la impide la regla anterior.
        if forced and len(new_password) == TEMP_PASSWORD_LENGTH and verify_password(new_password, current_hash):
            raise WeakPasswordError("La contraseña nueva debe ser distinta de la temporal.")
        password_hash = hash_password(new_password)
        with self._session_factory() as session:
            user = session.get(UserORM, user_id, with_for_update=True)
            if user is None or not user.active:
                raise LookupError("La cuenta no existe o está inactiva.")
            if user.password_hash != current_hash:
                # Otra operación (p. ej. un restablecimiento) cambió la clave
                # mientras se calculaba el hash: no se sobrescribe.
                raise WrongCurrentPasswordError()
            user.password_hash = password_hash
            user.must_change_password = False
            user.temp_password_expires_at = None
            if session_token:
                current_token_hash = self._hash_token(session_token)
                session.execute(
                    delete(AuthSessionORM).where(
                        AuthSessionORM.user_id == user_id,
                        AuthSessionORM.token_hash != current_token_hash,
                    )
                )
            session.commit()
            result = self._to_user(user)
        self.invalidate_user(user_id)
        return result

    # ------------------------------------------------------------------
    # Sesión por petición (REN-01: caché en memoria; SEG-08: inactividad)
    # ------------------------------------------------------------------
    _CACHE_MAX = 5000

    def _cache(self) -> dict:
        return self._auth_cache

    def _cache_drop(self, token_hash: str) -> None:
        with self._auth_cache_lock:
            self._auth_epoch += 1
            self._auth_cache.pop(token_hash, None)

    def invalidate_user(self, user_id: int) -> None:
        """Olvida las sesiones en caché de una cuenta (cambio o
        restablecimiento de clave, baja, cierre de sesión)."""
        with self._auth_cache_lock:
            self._auth_epoch += 1
            for token_hash in [k for k, v in self._auth_cache.items() if v[0].id == user_id]:
                self._auth_cache.pop(token_hash, None)

    def cached_user(self, token: Optional[str]) -> Optional[AuthenticatedUser]:
        """Ruta rápida sin acceso a la base. Devuelve `None` si hay que consultar."""
        ttl = settings.auth_cache_seconds()
        if not token or ttl <= 0:
            return None
        try:
            entry = self._cache().get(self._hash_token(token))
        except UnicodeEncodeError:
            return None
        if entry is None or time.monotonic() - entry[1] > ttl:
            return None
        return entry[0]

    def user_for_token(self, token: Optional[str]) -> Optional[AuthenticatedUser]:
        if not token:
            return None
        cached = self.cached_user(token)
        if cached is not None:
            return cached
        try:
            token_hash = self._hash_token(token)
        except UnicodeEncodeError:
            return None
        now = datetime.now(timezone.utc)
        epoch = self._auth_epoch
        idle = timedelta(minutes=settings.session_idle_minutes())
        with self._session_factory() as session:
            found = session.execute(
                select(AuthSessionORM, UserORM, RoleORM.name)
                .join(UserORM, UserORM.id == AuthSessionORM.user_id)
                .join(RoleORM, RoleORM.id == UserORM.role_id)
                .where(AuthSessionORM.token_hash == token_hash, AuthSessionORM.expires_at > now)
            ).first()
            if found is None or not found[1].active:
                self._cache_drop(token_hash)
                return None
            record, user_row, role_name = found
            last_seen = record.last_seen_at or record.created_at or now
            if last_seen.tzinfo is None:
                last_seen = last_seen.replace(tzinfo=timezone.utc)
            if now - last_seen > idle:
                session.execute(delete(AuthSessionORM).where(AuthSessionORM.token_hash == token_hash))
                session.commit()
                self._cache_drop(token_hash)
                return None
            if now - last_seen > timedelta(seconds=60):
                record.last_seen_at = now      # como máximo una escritura por minuto y sesión
                session.commit()
            user = AuthenticatedUser(
                id=user_row.id, username=user_row.username, full_name=user_row.full_name,
                role=role_name, must_change_password=user_row.must_change_password,
            )
        if settings.auth_cache_seconds() > 0:
            with self._auth_cache_lock:
                # Si hubo una revocación durante la lectura, lo leído puede ser
                # anterior a ella: se usa en esta petición, pero no se guarda.
                if self._auth_epoch == epoch:
                    if len(self._auth_cache) >= self._CACHE_MAX:
                        self._auth_cache.clear()
                    self._auth_cache[token_hash] = (user, time.monotonic())
        return user

    def logout(self, token: Optional[str]) -> None:
        if not token:
            return
        try:
            token_hash = self._hash_token(token)
        except UnicodeEncodeError:
            return
        with self._session_factory() as session:
            session.execute(delete(AuthSessionORM).where(AuthSessionORM.token_hash == token_hash))
            session.commit()
        self._cache_drop(token_hash)

    def has_course_access(self, user: AuthenticatedUser, course_id: int) -> bool:
        if user.role == ROLE_ADMIN:
            return True
        with self._session_factory() as session:
            if user.role == ROLE_STUDENT:
                return session.execute(
                    select(StudentORM.id).where(
                        StudentORM.user_id == user.id,
                        StudentORM.course_id == course_id,
                        StudentORM.active.is_(True),
                    )
                ).scalar_one_or_none() is not None
            return session.execute(
                select(TeacherCourseORM.teacher_id).where(
                    TeacherCourseORM.teacher_id == user.id,
                    TeacherCourseORM.course_id == course_id,
                )
            ).scalar_one_or_none() is not None

    def course_ids_for_user(self, user: AuthenticatedUser) -> List[int]:
        with self._session_factory() as session:
            query = select(CourseORM.id).order_by(CourseORM.id)
            if user.role == ROLE_STUDENT:
                query = (
                    select(StudentORM.course_id)
                    .where(StudentORM.user_id == user.id, StudentORM.active.is_(True))
                    .distinct()
                    .order_by(StudentORM.course_id)
                )
            elif user.role != ROLE_ADMIN:
                query = query.join(TeacherCourseORM).where(
                    TeacherCourseORM.teacher_id == user.id
                )
            return list(session.execute(query).scalars().all())

    def cycle_ids_for_user(self, user: AuthenticatedUser) -> List[int]:
        with self._session_factory() as session:
            query = select(AcademicCycleORM.id).join(CourseORM).distinct().order_by(
                AcademicCycleORM.id
            )
            if user.role == ROLE_STUDENT:
                query = (
                    select(AcademicCycleORM.id)
                    .join(CourseORM)
                    .join(StudentORM, StudentORM.course_id == CourseORM.id)
                    .where(StudentORM.user_id == user.id, StudentORM.active.is_(True))
                    .distinct()
                    .order_by(AcademicCycleORM.id)
                )
            elif user.role != ROLE_ADMIN:
                query = query.join(TeacherCourseORM).where(
                    TeacherCourseORM.teacher_id == user.id
                )
                assigned = set(session.execute(query).scalars().all())
                # HU-C3: el docente también ve los ciclos que él mismo
                # registró, aunque todavía no tengan cursos.
                owned = set(session.execute(
                    select(AcademicCycleORM.id).where(
                        AcademicCycleORM.owner_teacher_id == user.id
                    )
                ).scalars().all())
                return sorted(assigned | owned)
            return list(session.execute(query).scalars().all())

    def teachers(self) -> list[dict]:
        with self._session_factory() as session:
            teachers = session.execute(
                select(UserORM).join(RoleORM).where(
                    RoleORM.name == ROLE_TEACHER
                ).order_by(UserORM.full_name, UserORM.id)
            ).scalars().all()
            courses: dict[int, list[int]] = {}
            for teacher_id, course_id in session.execute(
                select(TeacherCourseORM.teacher_id, TeacherCourseORM.course_id)
                .order_by(TeacherCourseORM.course_id)
            ).all():
                courses.setdefault(teacher_id, []).append(course_id)
            result = []
            for teacher in teachers:
                course_ids = courses.get(teacher.id, [])
                result.append({
                    "id": teacher.id,
                    "username": teacher.username,
                    "full_name": teacher.full_name,
                    "last_names": teacher.last_names,
                    "first_names": teacher.first_names,
                    "dni": teacher.dni,
                    "phone_number": teacher.phone_number,
                    "email": teacher.email,
                    "active": teacher.active,
                    "role": ROLE_TEACHER,
                    "course_ids": list(course_ids),
                })
            return result

    def update_teacher(
        self,
        teacher_id: int,
        username: Optional[str],
        full_name: Optional[str],
        dni: str,
        email: str,
        phone_number: Optional[str],
        last_names: Optional[str] = None,
        first_names: Optional[str] = None,
    ) -> dict:
        dni = (dni or "").strip().upper()
        username = (username or "").strip() or dni
        last_names, first_names, full_name = _teacher_names(last_names, first_names, full_name)
        email = (email or "").strip()
        if not username or not full_name or not dni or not email:
            raise ValueError("DNI, apellidos, nombres y correo son obligatorios.")
        with self._session_factory() as session:
            teacher = session.execute(
                select(UserORM)
                .join(RoleORM)
                .where(UserORM.id == teacher_id, RoleORM.name == ROLE_TEACHER)
            ).scalar_one_or_none()
            if teacher is None:
                raise LookupError(f"Docente {teacher_id} no encontrado.")
            if session.execute(
                select(UserORM.id).where(
                    UserORM.username == username, UserORM.id != teacher_id
                )
            ).scalar_one_or_none() is not None:
                raise ValueError("Ese nombre de usuario ya está registrado.")
            if session.execute(
                select(UserORM.id).where(
                    func.lower(UserORM.email) == email.lower(),
                    UserORM.id != teacher_id,
                )
            ).scalar_one_or_none() is not None:
                raise ValueError("Ese correo ya está asociado a una cuenta.")
            if session.execute(
                select(UserORM.id).where(
                    func.upper(UserORM.dni) == dni, UserORM.id != teacher_id
                )
            ).scalar_one_or_none() is not None:
                raise ValueError("Ese DNI/identificador ya está asociado a una cuenta.")
            teacher.username = username
            teacher.full_name = full_name
            teacher.last_names = last_names
            teacher.first_names = first_names
            teacher.dni = dni
            teacher.email = email
            teacher.phone_number = (
                phone_number.strip() if phone_number and phone_number.strip() else None
            )
            session.commit()
            response = self._teacher_response(teacher)
        self.invalidate_user(teacher_id)
        return response

    def set_teacher_active(self, teacher_id: int, active: bool) -> dict:
        with self._session_factory() as session:
            teacher = session.execute(
                select(UserORM)
                .join(RoleORM)
                .where(UserORM.id == teacher_id, RoleORM.name == ROLE_TEACHER)
            ).scalar_one_or_none()
            if teacher is None:
                raise LookupError(f"Docente {teacher_id} no encontrado.")
            teacher.active = active
            if not active:
                session.execute(
                    delete(AuthSessionORM).where(AuthSessionORM.user_id == teacher_id)
                )
            session.commit()
            response = self._teacher_response(teacher)
        self.invalidate_user(teacher_id)
        return response

    def assign_courses(self, teacher_id: int, course_ids: List[int]) -> bool:
        with self._session_factory() as session:
            teacher = session.execute(
                select(UserORM)
                .join(RoleORM)
                .where(
                    UserORM.id == teacher_id,
                    RoleORM.name == ROLE_TEACHER,
                    UserORM.active.is_(True),
                )
            ).scalar_one_or_none()
            if teacher is None:
                return False
            self._validate_course_ids(session, course_ids)
            session.execute(
                delete(TeacherCourseORM).where(TeacherCourseORM.teacher_id == teacher_id)
            )
            session.add_all(
                TeacherCourseORM(teacher_id=teacher_id, course_id=course_id)
                for course_id in course_ids
            )
            session.commit()
            return True

    def add_course_assignment(self, teacher_id: int, course_id: int) -> None:
        """HU-C4: el curso que registra un docente queda asignado a él."""
        with self._session_factory() as session:
            exists = session.execute(
                select(TeacherCourseORM.teacher_id).where(
                    TeacherCourseORM.teacher_id == teacher_id,
                    TeacherCourseORM.course_id == course_id,
                )
            ).scalar_one_or_none()
            if exists is None:
                session.add(TeacherCourseORM(teacher_id=teacher_id, course_id=course_id))
                session.commit()

    @staticmethod
    def _validate_course_ids(session: Session, course_ids: List[int]) -> None:
        existing_ids = set(
            session.execute(select(CourseORM.id).where(CourseORM.id.in_(course_ids)))
            .scalars().all()
        ) if course_ids else set()
        if existing_ids != set(course_ids):
            raise ValueError("Uno o más cursos no existen.")

    @staticmethod
    def _teacher_response(teacher: UserORM) -> dict:
        return {
            "id": teacher.id,
            "username": teacher.username,
            "full_name": teacher.full_name,
            "last_names": teacher.last_names,
            "first_names": teacher.first_names,
            "dni": teacher.dni,
            "phone_number": teacher.phone_number,
            "email": teacher.email,
            "active": teacher.active,
            "role": ROLE_TEACHER,
            "course_ids": sorted(assignment.course_id for assignment in teacher.course_assignments),
        }

    @staticmethod
    def _student_response(session: Session, student: UserORM) -> dict:
        course_ids = session.execute(
            select(StudentORM.course_id)
            .where(StudentORM.user_id == student.id, StudentORM.active.is_(True))
            .distinct()
            .order_by(StudentORM.course_id)
        ).scalars().all()
        return {
            "id": student.id,
            "username": student.username,
            "full_name": student.full_name,
            "email": student.email,
            "role": ROLE_STUDENT,
            "course_ids": list(course_ids),
        }

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("ascii")).hexdigest()

    @staticmethod
    def _to_user(row: UserORM) -> AuthenticatedUser:
        return AuthenticatedUser(
            id=row.id,
            username=row.username,
            full_name=row.full_name,
            role=row.role.name,
            must_change_password=row.must_change_password,
        )

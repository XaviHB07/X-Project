"""Implementaciones in-memory de los repositorios + una "base de datos"
en proceso (`InMemoryDatabase`) que las respalda a todas.

El punto de diseño más importante de este archivo es `write_lock`: un
`threading.Lock` que `get_candidates_for_update` adquiere y que solo se
libera cuando la unidad de trabajo hace `commit()` o `rollback()`. Esto
reproduce, de forma simplificada, la misma garantía que
`SELECT ... FOR UPDATE` da en una base de datos real: mientras una
"transacción" tiene el candado, ninguna otra puede leer-para-actualizar
ni escribir el estado, así que no hay forma de que se pierda una
actualización por una carrera entre threads. `tests/test_concurrency.py`
lo demuestra lanzando varios threads a competir por los mismos
estudiantes.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from src.domain.entities import (
    AcademicCycle,
    AttendanceRecord,
    ClassSession,
    Course,
    CourseEvaluation,
    CourseGroupPlan,
    CourseMaterial,
    CourseMaterialContent,
    DecisionRun,
    ExposureTimeSettings,
    GroupExposition,
    GroupExpositionMemberEntry,
    GroupExpositionMemberScore,
    Student,
    StudentAccount,
    StudentEvaluationHistory,
    EvaluationStudentRecord,
    StudentGroup,
    StudentParticipation,
    StudentReviewRequest,
    SyllabusEntry,
    SelectedGroupExposition,
)
from src.domain.value_objects import (
    Candidate,
    GenericCountersUpdate,
    PosteriorUpdate,
    SelectionEventRecord,
)
from src.repositories.interfaces import (
    AcademicCycleRepository,
    AttendanceRepository,
    ClassSessionRepository,
    CourseRepository,
    CourseMaterialRepository,
    ExposureTimeSettingsRepository,
    DecisionRunRepository,
    AcademicCycleInUseError,
    CourseInUseError,
    DuplicateAcademicCycleError,
    DuplicateCourseCodeError,
    DuplicateStudentError,
    EventRepository,
    GroupExpositionRepository,
    GroupPlanRepository,
    InvalidParticipationStudentError,
    ParticipationDecisionNotFoundError,
    ParticipationRepository,
    CourseEvaluationRepository,
    StudentReviewRequestRepository,
    StudentRepository,
    StudentAccountRepository,
    StudentStateRepository,
    SyllabusRepository,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class _MutableStudentState:
    """Representación interna MUTABLE del estado bayesiano.

    A diferencia de `domain.value_objects.Candidate` (inmutable, lo que
    ven las estrategias), esta clase es un detalle interno de
    almacenamiento -- el equivalente in-memory de una fila de la tabla
    `student_state`. Nunca se expone fuera de este módulo.
    """

    student_id: int
    alpha: float
    beta: float
    n_present: int = 0
    n_selected: int = 0
    updated_at: datetime = field(default_factory=_utcnow)

    def to_candidate(self) -> Candidate:
        return Candidate(
            student_id=self.student_id,
            alpha=self.alpha,
            beta=self.beta,
            n_present=self.n_present,
            n_selected=self.n_selected,
        )


class InMemoryDatabase:
    """"Base de datos" en memoria compartida por todos los repositorios
    in-memory de una misma instancia. Pensada para vivir durante todo un
    proceso (una simulación completa, o la vida de un test).
    """

    def __init__(self) -> None:
        self.courses: Dict[int, Course] = {}
        self.course_materials: Dict[int, tuple[CourseMaterial, CourseMaterialContent]] = {}
        self.exposure_time_settings: Dict[int, ExposureTimeSettings] = {}
        self.cycles: Dict[int, AcademicCycle] = {}
        self.students: Dict[int, Student] = {}
        self.student_accounts: Dict[int, StudentAccount] = {}
        self.student_states: Dict[int, _MutableStudentState] = {}
        self.class_sessions: Dict[int, ClassSession] = {}
        self.syllabus: Dict[int, SyllabusEntry] = {}
        self.attendance: Dict[Tuple[int, int], AttendanceRecord] = {}
        self.decision_runs: Dict[int, DecisionRun] = {}
        self.events: List[SelectionEventRecord] = []
        self.participations: Dict[Tuple[int, int], StudentParticipation] = {}
        self.evaluations: Dict[int, CourseEvaluation] = {}
        self.evaluation_results: Dict[Tuple[int, int], EvaluationStudentRecord] = {}
        self.review_requests: Dict[int, StudentReviewRequest] = {}
        self.group_plans: Dict[int, CourseGroupPlan] = {}
        self.group_expositions: Dict[int, GroupExposition] = {}
        self.selected_group_expositions: Dict[int, SelectedGroupExposition] = {}

        self._counters: Dict[str, int] = {}
        self._meta_lock = threading.Lock()  # protege solo la asignación de ids
        self.write_lock = threading.Lock()  # emula SELECT ... FOR UPDATE (ver docstring del módulo)

    def next_id(self, table: str) -> int:
        with self._meta_lock:
            self._counters[table] = self._counters.get(table, 0) + 1
            return self._counters[table]


class InMemoryCourseRepository(CourseRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def _code_taken(
        self, code: str, cycle_id: Optional[int], exclude_id: Optional[int] = None
    ) -> bool:
        return any(
            course.code is not None
            and course.code.upper() == code.upper()
            and course.cycle_id == cycle_id
            and course.id != exclude_id
            for course in self._db.courses.values()
        )

    def create(
        self, name: str, cycle_id: Optional[int] = None, code: Optional[str] = None
    ) -> Course:
        if code and self._code_taken(code, cycle_id):
            raise DuplicateCourseCodeError(f"El código “{code}” ya existe en el ciclo.")
        course = Course(
            id=self._db.next_id("courses"),
            name=name,
            created_at=_utcnow(),
            cycle_id=cycle_id,
            code=code or None,
        )
        self._db.courses[course.id] = course
        return course

    def get(self, course_id: int) -> Optional[Course]:
        return self._db.courses.get(course_id)

    def list_all(self) -> List[Course]:
        return sorted(self._db.courses.values(), key=lambda c: c.id)

    def update(
        self,
        course_id: int,
        *,
        name: Optional[str] = None,
        code: Optional[str] = None,
        enabled: Optional[bool] = None,
        clear_code: bool = False,
    ) -> Optional[Course]:
        current = self._db.courses.get(course_id)
        if current is None:
            return None
        changes = {}
        if clear_code:
            changes["code"] = None
        elif code is not None and code != current.code:
            if self._code_taken(code, current.cycle_id, exclude_id=course_id):
                raise DuplicateCourseCodeError(f"El código “{code}” ya existe en el ciclo.")
            changes["code"] = code
        if name is not None:
            changes["name"] = name
        if enabled is not None:
            changes["enabled"] = enabled
        updated = replace(current, **changes)
        self._db.courses[course_id] = updated
        return updated

    def count_associated_data(self, course_id: int) -> int:
        db = self._db
        return (
            sum(1 for s in db.students.values() if s.course_id == course_id)
            + sum(1 for s in db.class_sessions.values() if s.course_id == course_id)
            + sum(1 for e in db.syllabus.values() if e.course_id == course_id)
            + sum(1 for m, _ in db.course_materials.values() if m.course_id == course_id)
            + sum(1 for e in db.evaluations.values() if e.course_id == course_id)
            + sum(1 for g in db.group_plans.values() if g.course_id == course_id)
            + sum(1 for g in db.group_expositions.values() if g.course_id == course_id)
            + sum(1 for r in db.review_requests.values() if r.course_id == course_id)
        )

    def delete(self, course_id: int) -> bool:
        if course_id not in self._db.courses:
            return False
        if self.count_associated_data(course_id):
            raise CourseInUseError(
                "El curso tiene datos asociados (matrícula, sesiones, materiales, "
                "evaluaciones o actividades): deshabilítalo para conservar su histórico."
            )
        self._db.exposure_time_settings.pop(course_id, None)
        del self._db.courses[course_id]
        return True

    def claim_roster_import(self, course_id: int) -> bool:
        with self._db._meta_lock:
            course = self._db.courses.get(course_id)
            if course is None or course.cycle_id is None or course.roster_imported_at is not None:
                return False
            self._db.courses[course_id] = replace(course, roster_imported_at=_utcnow())
            return True


class InMemoryExposureTimeSettingsRepository(ExposureTimeSettingsRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def get_or_create(self, course_id: int) -> ExposureTimeSettings:
        settings = self._db.exposure_time_settings.get(course_id)
        if settings is None:
            settings = ExposureTimeSettings(
                course_id=course_id,
                min_minutes=1,
                max_minutes=5,
                min_score=0,
                max_score=5,
                updated_at=_utcnow(),
            )
            self._db.exposure_time_settings[course_id] = settings
        return settings

    def update(
        self,
        course_id: int,
        min_minutes: int,
        max_minutes: int,
        min_score: float,
        max_score: float,
    ) -> ExposureTimeSettings:
        settings = ExposureTimeSettings(
            course_id=course_id,
            min_minutes=min_minutes,
            max_minutes=max_minutes,
            min_score=min_score,
            max_score=max_score,
            updated_at=_utcnow(),
        )
        self._db.exposure_time_settings[course_id] = settings
        return settings


class InMemoryCourseMaterialRepository(CourseMaterialRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def create(
        self,
        course_id: int,
        class_session_id: Optional[int],
        file_name: str,
        title: str,
        topic: Optional[str],
        content_type: str,
        size_bytes: int,
        file_data: bytes,
        extracted_text: str,
    ) -> CourseMaterial:
        now = _utcnow()
        material = CourseMaterial(
            id=self._db.next_id("course_materials"),
            course_id=course_id,
            class_session_id=class_session_id,
            file_name=file_name,
            title=title,
            topic=topic,
            content_type=content_type,
            size_bytes=size_bytes,
            created_at=now,
            updated_at=now,
        )
        self._db.course_materials[material.id] = (
            material,
            CourseMaterialContent(
                file_name=file_name,
                content_type=content_type,
                file_data=file_data,
                extracted_text=extracted_text,
            ),
        )
        return material

    def get(self, course_id: int, material_id: int) -> Optional[CourseMaterial]:
        stored = self._db.course_materials.get(material_id)
        return stored[0] if stored and stored[0].course_id == course_id else None

    def get_content(
        self, course_id: int, material_id: int
    ) -> Optional[CourseMaterialContent]:
        stored = self._db.course_materials.get(material_id)
        return stored[1] if stored and stored[0].course_id == course_id else None

    def list_by_course(self, course_id: int) -> List[CourseMaterial]:
        materials = [
            material
            for material, _ in self._db.course_materials.values()
            if material.course_id == course_id
        ]
        return sorted(materials, key=lambda material: (material.created_at, material.id), reverse=True)

    def replace_file(
        self,
        course_id: int,
        material_id: int,
        file_name: str,
        content_type: str,
        size_bytes: int,
        file_data: bytes,
        extracted_text: str,
    ) -> Optional[CourseMaterial]:
        stored = self._db.course_materials.get(material_id)
        if stored is None or stored[0].course_id != course_id:
            return None
        material = replace(
            stored[0],
            file_name=file_name,
            content_type=content_type,
            size_bytes=size_bytes,
            updated_at=_utcnow(),
        )
        content = CourseMaterialContent(
            file_name=file_name,
            content_type=content_type,
            file_data=file_data,
            extracted_text=extracted_text,
        )
        self._db.course_materials[material_id] = (material, content)
        return material

    def delete(self, course_id: int, material_id: int) -> bool:
        stored = self._db.course_materials.get(material_id)
        if stored is None or stored[0].course_id != course_id:
            return False
        del self._db.course_materials[material_id]
        return True

class InMemoryAcademicCycleRepository(AcademicCycleRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def _name_taken(
        self, name: str, owner_teacher_id: Optional[int], exclude_id: Optional[int] = None
    ) -> bool:
        return any(
            cycle.name == name
            and cycle.owner_teacher_id == owner_teacher_id
            and cycle.id != exclude_id
            for cycle in self._db.cycles.values()
        )

    def create(
        self,
        name: str,
        starts_on: Optional[date] = None,
        ends_on: Optional[date] = None,
        owner_teacher_id: Optional[int] = None,
        specialty_id: Optional[int] = None,
    ) -> AcademicCycle:
        if self._name_taken(name, owner_teacher_id):
            raise DuplicateAcademicCycleError(f"El ciclo “{name}” ya existe.")
        cycle = AcademicCycle(
            id=self._db.next_id("cycles"),
            name=name,
            created_at=_utcnow(),
            starts_on=starts_on,
            ends_on=ends_on,
            enabled=True,
            owner_teacher_id=owner_teacher_id,
            specialty_id=specialty_id,
        )
        self._db.cycles[cycle.id] = cycle
        return cycle

    def get(self, cycle_id: int) -> Optional[AcademicCycle]:
        return self._db.cycles.get(cycle_id)

    def list_all(self) -> List[AcademicCycle]:
        return sorted(self._db.cycles.values(), key=lambda cycle: cycle.id)

    def set_starts_on(self, cycle_id: int, starts_on: date) -> Optional[AcademicCycle]:
        return self.update(cycle_id, starts_on=starts_on)

    def update(
        self,
        cycle_id: int,
        *,
        name: Optional[str] = None,
        starts_on: Optional[date] = None,
        ends_on: Optional[date] = None,
        enabled: Optional[bool] = None,
        clear_ends_on: bool = False,
        specialty_id: Optional[int] = None,
    ) -> Optional[AcademicCycle]:
        current = self._db.cycles.get(cycle_id)
        if current is None:
            return None
        changes = {}
        if name is not None and name != current.name:
            if self._name_taken(name, current.owner_teacher_id, exclude_id=cycle_id):
                raise DuplicateAcademicCycleError(f"El ciclo “{name}” ya existe.")
            changes["name"] = name
        if starts_on is not None:
            changes["starts_on"] = starts_on
        if clear_ends_on:
            changes["ends_on"] = None
        elif ends_on is not None:
            changes["ends_on"] = ends_on
        if enabled is not None:
            changes["enabled"] = enabled
        if specialty_id is not None:
            changes["specialty_id"] = specialty_id
        updated = replace(current, **changes)
        self._db.cycles[cycle_id] = updated
        return updated

    def count_courses(self, cycle_id: int) -> int:
        return sum(1 for course in self._db.courses.values() if course.cycle_id == cycle_id)

    def delete(self, cycle_id: int) -> bool:
        if cycle_id not in self._db.cycles:
            return False
        if self.count_courses(cycle_id):
            raise AcademicCycleInUseError(
                "El ciclo tiene cursos asociados: deshabilítalo para conservar su histórico."
            )
        del self._db.cycles[cycle_id]
        return True


class InMemoryStudentAccountRepository(StudentAccountRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def get_by_email(self, email: str) -> Optional[StudentAccount]:
        email = email.lower()
        return next(
            (account for account in self._db.student_accounts.values()
             if account.email and account.email.lower() == email),
            None,
        )

    def get_by_username(self, username: str) -> Optional[StudentAccount]:
        return next(
            (account for account in self._db.student_accounts.values()
             if account.username == username),
            None,
        )

    def update_username(self, account_id: int, username: str) -> StudentAccount:
        account = self._db.student_accounts.get(account_id)
        if account is None:
            raise LookupError(f"Cuenta de estudiante {account_id} no encontrada.")
        if any(
            other.id != account_id and other.username == username
            for other in self._db.student_accounts.values()
        ):
            raise ValueError("Ese nombre de usuario ya está registrado.")
        updated = replace(account, username=username)
        self._db.student_accounts[account_id] = updated
        return updated

    def has_enrollments_outside_course(self, account_id: int, course_id: int) -> bool:
        return any(
            s.user_id == account_id and s.course_id != course_id
            for s in self._db.students.values()
        )

    def create_student(
        self, username: str, full_name: str, email: Optional[str], password_hash: str,
        temp_password_expires_at=None,
    ) -> StudentAccount:
        del password_hash, temp_password_expires_at
        if self.get_by_username(username) is not None:
            raise ValueError("Ese nombre de usuario ya está registrado.")
        account = StudentAccount(
            id=self._db.next_id("student_accounts"),
            username=username,
            full_name=full_name,
            email=email,
            role="estudiante",
            active=True,
        )
        self._db.student_accounts[account.id] = account
        if email:
            for student_id, student in self._db.students.items():
                if student.email and student.email.lower() == email.lower():
                    self._db.students[student_id] = replace(student, user_id=account.id)
        return account


class InMemoryStudentRepository(StudentRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def get_or_create(
        self,
        course_id: int,
        external_ref: str,
        display_name: str,
        alpha_init: float,
        beta_init: float,
        phone_number: Optional[str] = None,
        email: Optional[str] = None,
        user_id: Optional[int] = None,
        roster_number: Optional[str] = None,
        specialty: Optional[str] = None,
        student_condition: Optional[str] = None,
        times_repeated: Optional[str] = None,
    ) -> Student:
        for s in self._db.students.values():
            if s.course_id == course_id and s.external_ref == external_ref:
                return s

        student = Student(
            id=self._db.next_id("students"),
            course_id=course_id,
            external_ref=external_ref,
            display_name=display_name,
            created_at=_utcnow(),
            phone_number=phone_number,
            email=email,
            user_id=user_id,
            roster_number=roster_number,
            specialty=specialty,
            student_condition=student_condition,
            times_repeated=times_repeated,
        )
        self._db.students[student.id] = student
        self._db.student_states[student.id] = _MutableStudentState(
            student_id=student.id, alpha=alpha_init, beta=beta_init
        )
        return student

    def upsert_from_roster(
        self,
        course_id: int,
        external_ref: str,
        display_name: str,
        alpha_init: float,
        beta_init: float,
        phone_number: Optional[str] = None,
        email: Optional[str] = None,
        user_id: Optional[int] = None,
        roster_number: Optional[str] = None,
        specialty: Optional[str] = None,
        student_condition: Optional[str] = None,
        times_repeated: Optional[str] = None,
    ) -> Tuple[Student, str]:
        for s in self._db.students.values():
            if s.course_id == course_id and s.external_ref == external_ref:
                if (
                    s.display_name == display_name
                    and s.active
                    and (phone_number is None or s.phone_number == phone_number)
                    and (email is None or s.email == email)
                    and (user_id is None or s.user_id == user_id)
                    and (roster_number is None or s.roster_number == roster_number)
                    and (specialty is None or s.specialty == specialty)
                    and (student_condition is None or s.student_condition == student_condition)
                    and (times_repeated is None or s.times_repeated == times_repeated)
                ):
                    return s, "unchanged"
                updated = replace(
                    s,
                    display_name=display_name,
                    active=True,
                    phone_number=phone_number if phone_number is not None else s.phone_number,
                    email=email if email is not None else s.email,
                    user_id=user_id if user_id is not None else s.user_id,
                    roster_number=roster_number if roster_number is not None else s.roster_number,
                    specialty=specialty if specialty is not None else s.specialty,
                    student_condition=student_condition if student_condition is not None else s.student_condition,
                    times_repeated=times_repeated if times_repeated is not None else s.times_repeated,
                )
                self._db.students[s.id] = updated
                return updated, "updated"
        student = self.get_or_create(
            course_id, external_ref, display_name, alpha_init, beta_init,
            phone_number, email, user_id, roster_number, specialty,
            student_condition, times_repeated,
        )
        return student, "created"

    def update(
        self,
        student_id: int,
        external_ref: Optional[str] = None,
        display_name: Optional[str] = None,
        active: Optional[bool] = None,
        phone_number: Optional[str] = None,
        email: Optional[str] = None,
    ) -> Optional[Student]:
        current = self._db.students.get(student_id)
        if current is None:
            return None
        if external_ref is not None and external_ref != current.external_ref:
            for other in self._db.students.values():
                if other.course_id == current.course_id and other.external_ref == external_ref:
                    raise DuplicateStudentError(
                        f"Ya existe un estudiante con el código {external_ref!r} en este curso."
                    )
        changes = {
            key: value
            for key, value in (
                ("external_ref", external_ref),
                ("display_name", display_name),
                ("active", active),
            )
            if value is not None
        }
        if phone_number is not None:
            changes["phone_number"] = phone_number or None
        if email is not None:
            changes["email"] = email or None
        updated = replace(current, **changes)
        self._db.students[student_id] = updated
        return updated

    def get(self, student_id: int) -> Optional[Student]:
        return self._db.students.get(student_id)

    def list_by_course(self, course_id: int, include_inactive: bool = False) -> List[Student]:
        return sorted(
            (
                s
                for s in self._db.students.values()
                if s.course_id == course_id and (include_inactive or s.active)
            ),
            key=lambda s: s.id,
        )


class InMemoryStudentStateRepository(StudentStateRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def get_candidates_for_update(self, student_ids: Sequence[int]) -> List[Candidate]:
        # Adquiere el candado "de escritura" de toda la base in-memory y
        # lo mantiene hasta que la Unit of Work llame a commit/rollback
        # (ver `InMemoryUnitOfWork`). Es deliberadamente grueso (bloquea
        # TODA la base, no solo las filas pedidas) -- igual que hace
        # SQLite en disco -- porque el objetivo aquí es demostrar la
        # ausencia de "lost updates", no maximizar el paralelismo de la
        # simulación.
        self._db.write_lock.acquire()
        return [
            self._db.student_states[i].to_candidate()
            for i in student_ids
            if i in self._db.student_states
        ]

    def get_candidates_readonly(self, student_ids: Sequence[int]) -> List[Candidate]:
        return [
            self._db.student_states[i].to_candidate()
            for i in student_ids
            if i in self._db.student_states
        ]

    def get_all_candidates_for_course(self, course_id: int) -> List[Candidate]:
        ids = [s.id for s in self._db.students.values() if s.course_id == course_id]
        return self.get_candidates_readonly(ids)

    def apply_updates(
        self,
        generic_updates: List[GenericCountersUpdate],
        posterior_updates: List[PosteriorUpdate],
    ) -> None:
        posterior_by_id: Dict[int, PosteriorUpdate] = {u.student_id: u for u in posterior_updates}
        for g in generic_updates:
            state = self._db.student_states[g.student_id]
            p = posterior_by_id.get(g.student_id)
            state.n_present += 1 if g.present else 0
            state.n_selected += 1 if g.selected else 0
            state.alpha += p.delta_alpha if p else 0.0
            state.beta += p.delta_beta if p else 0.0
            state.updated_at = _utcnow()


class InMemoryClassSessionRepository(ClassSessionRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def create(
        self,
        course_id: int,
        label: Optional[str] = None,
        session_date: Optional[date] = None,
        topic: Optional[str] = None,
    ) -> ClassSession:
        now = _utcnow()
        session = ClassSession(
            id=self._db.next_id("class_sessions"),
            course_id=course_id,
            created_at=now,
            label=label,
            session_date=session_date or now.date(),
            topic=topic,
        )
        self._db.class_sessions[session.id] = session
        return session

    def get(self, class_session_id: int) -> Optional[ClassSession]:
        return self._db.class_sessions.get(class_session_id)

    def list_by_course(self, course_id: int) -> List[ClassSession]:
        return sorted(
            (s for s in self._db.class_sessions.values() if s.course_id == course_id),
            key=lambda s: s.id,
            reverse=True,
        )


class InMemorySyllabusRepository(SyllabusRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def upsert(self, course_id: int, session_date: date, topic: str) -> SyllabusEntry:
        for entry in self._db.syllabus.values():
            if entry.course_id == course_id and entry.session_date == session_date:
                updated = replace(entry, topic=topic)
                self._db.syllabus[entry.id] = updated
                return updated
        entry = SyllabusEntry(
            id=self._db.next_id("syllabus"), course_id=course_id, session_date=session_date, topic=topic
        )
        self._db.syllabus[entry.id] = entry
        return entry

    def get_topic_for_date(self, course_id: int, session_date: date) -> Optional[str]:
        for entry in self._db.syllabus.values():
            if entry.course_id == course_id and entry.session_date == session_date:
                return entry.topic
        return None

    def list_by_course(self, course_id: int) -> List[SyllabusEntry]:
        return sorted(
            (e for e in self._db.syllabus.values() if e.course_id == course_id),
            key=lambda e: e.session_date,
        )


class InMemoryAttendanceRepository(AttendanceRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def set_many(self, class_session_id: int, present_by_student: Dict[int, bool]) -> None:
        for student_id, present in present_by_student.items():
            self._db.attendance[(class_session_id, student_id)] = AttendanceRecord(
                class_session_id=class_session_id, student_id=student_id, present=bool(present)
            )

    def list_for_session(self, class_session_id: int) -> List[AttendanceRecord]:
        return sorted(
            (r for (sid, _), r in self._db.attendance.items() if sid == class_session_id),
            key=lambda r: r.student_id,
        )

    def present_ids(self, class_session_id: int) -> List[int]:
        return [r.student_id for r in self.list_for_session(class_session_id) if r.present]


class InMemoryDecisionRunRepository(DecisionRunRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def create(
        self,
        class_session_id: int,
        method_name: str,
        k_requested: int,
        k_selected: int,
        request_id: Optional[str],
    ) -> DecisionRun:
        run = DecisionRun(
            id=self._db.next_id("decision_runs"),
            class_session_id=class_session_id,
            method_name=method_name,
            k_requested=k_requested,
            k_selected=k_selected,
            created_at=_utcnow(),
            request_id=request_id,
        )
        self._db.decision_runs[run.id] = run
        return run

    def get(self, decision_run_id: int) -> Optional[DecisionRun]:
        return self._db.decision_runs.get(decision_run_id)


class InMemoryEventRepository(EventRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def log_decision(
        self,
        decision_run_id: int,
        considered_before: Dict[int, Candidate],
        selected_ids: List[int],
        posterior_updates: Dict[int, PosteriorUpdate],
    ) -> None:
        selected_set = set(selected_ids)
        for student_id, before in considered_before.items():
            p = posterior_updates.get(student_id)
            delta_alpha = p.delta_alpha if p else 0.0
            delta_beta = p.delta_beta if p else 0.0
            record = SelectionEventRecord(
                id=self._db.next_id("selection_events"),
                decision_run_id=decision_run_id,
                student_id=student_id,
                present=True,
                selected=student_id in selected_set,
                alpha_before=before.alpha,
                beta_before=before.beta,
                alpha_after=before.alpha + delta_alpha,
                beta_after=before.beta + delta_beta,
                created_at=_utcnow(),
            )
            self._db.events.append(record)

    def history_for_student(self, student_id: int, limit: int = 100) -> List[SelectionEventRecord]:
        matches = [e for e in self._db.events if e.student_id == student_id]
        matches.sort(key=lambda e: e.created_at, reverse=True)
        return matches[:limit]


class InMemoryParticipationRepository(ParticipationRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def record_many(
        self,
        course_id: int,
        decision_run_id: int,
        score_and_presence_by_student: Dict[int, Tuple[float, bool]],
        details_by_student: Optional[
            Dict[int, Tuple[Optional[str], Optional[str], int, bool]]
        ] = None,
    ) -> List[StudentParticipation]:
        details_by_student = details_by_student or {}
        run = self._db.decision_runs.get(decision_run_id)
        session = self._db.class_sessions.get(run.class_session_id) if run else None
        if session is None or session.course_id != course_id:
            raise ParticipationDecisionNotFoundError(
                f"La decisión {decision_run_id} no existe en el curso {course_id}."
            )
        selected_ids = {
            event.student_id
            for event in self._db.events
            if event.decision_run_id == decision_run_id and event.selected
        }
        if set(score_and_presence_by_student) != selected_ids:
            raise InvalidParticipationStudentError(
                "Registra exactamente a todos los estudiantes seleccionados en esta decisión."
            )

        records = []
        for student_id, (score, present) in score_and_presence_by_student.items():
            student = self._db.students[student_id]
            question, comment, difficulty, grade_visible = details_by_student.get(
                student_id, (None, None, 3, False)
            )
            key = (decision_run_id, student_id)
            record = self._db.participations.get(key)
            if record is None:
                record = StudentParticipation(
                    id=self._db.next_id("student_participations"),
                    decision_run_id=decision_run_id,
                    student_id=student_id,
                    score=score,
                    present=present,
                    created_at=_utcnow(),
                    external_ref=student.external_ref,
                    display_name=student.display_name,
                    difficulty=difficulty,
                    grade_visible=grade_visible,
                    question=question,
                    comment=comment,
                    voided=record.voided if record else False,
                )
            else:
                record = replace(
                    record,
                    score=score,
                    present=present,
                    difficulty=difficulty,
                    grade_visible=grade_visible,
                    question=question,
                    comment=comment,
                )
            self._db.participations[key] = record
            records.append(record)
        return records

    def list_by_course(self, course_id: int, limit: int = 200) -> List[StudentParticipation]:
        records = [
            record
            for record in self._db.participations.values()
            if self._db.class_sessions[
                self._db.decision_runs[record.decision_run_id].class_session_id
            ].course_id == course_id
        ]
        records.sort(key=lambda record: (record.created_at, record.id), reverse=True)
        return records[:limit]

    def set_grade_visibility(
        self, course_id: int, participation_id: int, visible: bool
    ) -> Optional[StudentParticipation]:
        for key, record in self._db.participations.items():
            if record.id != participation_id:
                continue
            run = self._db.decision_runs.get(record.decision_run_id)
            session = self._db.class_sessions.get(run.class_session_id) if run else None
            if session is None or session.course_id != course_id:
                return None
            updated = replace(record, grade_visible=visible)
            self._db.participations[key] = updated
            return updated
        return None

    def set_comment(
        self, course_id: int, participation_id: int, comment: Optional[str]
    ) -> Optional[StudentParticipation]:
        for key, record in self._db.participations.items():
            if record.id != participation_id:
                continue
            run = self._db.decision_runs.get(record.decision_run_id)
            session = self._db.class_sessions.get(run.class_session_id) if run else None
            if session is None or session.course_id != course_id:
                return None
            updated = replace(record, comment=comment)
            self._db.participations[key] = updated
            return updated
        return None

    def set_voided(
        self, course_id: int, participation_id: int, voided: bool
    ) -> Optional[StudentParticipation]:
        for key, record in self._db.participations.items():
            if record.id != participation_id:
                continue
            run = self._db.decision_runs.get(record.decision_run_id)
            session = self._db.class_sessions.get(run.class_session_id) if run else None
            if session is None or session.course_id != course_id:
                return None
            updated = replace(record, voided=voided)
            self._db.participations[key] = updated
            return updated
        return None

    def weekly_score_averages(
        self, course_id: int, start_on: date, end_on: date
    ) -> List[Tuple[int, date, float, int]]:
        grouped: Dict[Tuple[int, date], List[float]] = {}
        for record in self._db.participations.values():
            if record.voided:
                continue
            run = self._db.decision_runs[record.decision_run_id]
            session = self._db.class_sessions[run.class_session_id]
            if session.course_id != course_id or session.session_date is None:
                continue
            if not start_on <= session.session_date <= end_on:
                continue
            grouped.setdefault((record.student_id, session.session_date), []).append(record.score)
        return [
            (student_id, session_date, sum(scores) / len(scores), len(scores))
            for (student_id, session_date), scores in grouped.items()
        ]

    def weekly_details(
        self, course_id: int, student_id: int, start_on: date, end_on: date
    ) -> List[Tuple[StudentParticipation, date, datetime]]:
        details = []
        for record in self._db.participations.values():
            if record.student_id != student_id or record.voided:
                continue
            run = self._db.decision_runs[record.decision_run_id]
            session = self._db.class_sessions[run.class_session_id]
            if (
                session.course_id == course_id
                and session.session_date is not None
                and start_on <= session.session_date <= end_on
            ):
                details.append((record, session.session_date, run.created_at))
        return sorted(details, key=lambda item: (item[2], item[0].id))


class InMemoryCourseEvaluationRepository(CourseEvaluationRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def create(self, course_id: int, title: str) -> CourseEvaluation:
        evaluation = CourseEvaluation(
            id=self._db.next_id("course_evaluations"),
            course_id=course_id,
            title=title,
            created_at=_utcnow(),
        )
        self._db.evaluations[evaluation.id] = evaluation
        return evaluation

    def list_by_course(self, course_id: int) -> List[CourseEvaluation]:
        return sorted(
            (item for item in self._db.evaluations.values() if item.course_id == course_id),
            key=lambda item: (item.created_at, item.id),
            reverse=True,
        )

    def list_students(
        self, course_id: int, evaluation_id: int
    ) -> Optional[List[EvaluationStudentRecord]]:
        evaluation = self._db.evaluations.get(evaluation_id)
        if evaluation is None or evaluation.course_id != course_id:
            return None
        students = sorted(
            (
                student for student in self._db.students.values()
                if student.course_id == course_id and student.active
            ),
            key=lambda student: (student.display_name.casefold(), student.id),
        )
        return [
            self._db.evaluation_results.get((evaluation_id, student.id))
            or EvaluationStudentRecord(
                result_id=None,
                evaluation_id=evaluation_id,
                student_id=student.id,
                external_ref=student.external_ref,
                display_name=student.display_name,
                score=None,
                feedback=None,
                grade_visible=False,
            )
            for student in students
        ]

    def save_student_result(
        self,
        course_id: int,
        evaluation_id: int,
        student_id: int,
        score: Optional[float],
        feedback: Optional[str],
        grade_visible: bool,
    ) -> Optional[EvaluationStudentRecord]:
        evaluation = self._db.evaluations.get(evaluation_id)
        student = self._db.students.get(student_id)
        if (
            evaluation is None
            or evaluation.course_id != course_id
            or student is None
            or student.course_id != course_id
            or not student.active
        ):
            return None
        key = (evaluation_id, student_id)
        previous = self._db.evaluation_results.get(key)
        result = EvaluationStudentRecord(
            result_id=previous.result_id if previous else self._db.next_id("evaluation_results"),
            evaluation_id=evaluation_id,
            student_id=student_id,
            external_ref=student.external_ref,
            display_name=student.display_name,
            score=score,
            feedback=feedback,
            grade_visible=grade_visible,
        )
        self._db.evaluation_results[key] = result
        return result

    def list_for_student(self, student_user_id: int) -> List[StudentEvaluationHistory]:
        accounts = {
            account.id: account for account in self._db.student_accounts.values()
        }
        history = []
        for result in self._db.evaluation_results.values():
            student = self._db.students.get(result.student_id)
            account = accounts.get(student.user_id) if student and student.user_id else None
            evaluation = self._db.evaluations.get(result.evaluation_id)
            course = self._db.courses.get(evaluation.course_id) if evaluation else None
            if (
                student is None or not student.active or account is None
                or account.id != student_user_id or not result.grade_visible
                or evaluation is None or course is None
            ):
                continue
            history.append(StudentEvaluationHistory(
                result_id=result.result_id,
                evaluation_id=evaluation.id,
                course_id=course.id,
                course_name=course.name,
                title=evaluation.title,
                score=result.score,
                feedback=result.feedback,
                created_at=evaluation.created_at,
            ))
        return sorted(history, key=lambda item: (item.created_at, item.result_id), reverse=True)


class InMemoryStudentReviewRequestRepository(StudentReviewRequestRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def has_open_request(self, student_user_id, participation_id, evaluation_result_id) -> bool:
        return any(
            r.student_user_id == student_user_id
            and r.status in ("pending", "in_review")
            and r.participation_id == participation_id
            and r.evaluation_result_id == evaluation_result_id
            for r in self._db.review_requests.values()
        )

    def create_for_visible_target(
        self,
        student_user_id: int,
        participation_id: Optional[int],
        evaluation_result_id: Optional[int],
        reason: str,
    ) -> Optional[StudentReviewRequest]:
        if (participation_id is None) == (evaluation_result_id is None):
            return None
        accounts = {account.id: account for account in self._db.student_accounts.values()}
        target_score = None
        target_name = "Evaluación"
        course_id = None
        student = None
        if participation_id is not None:
            participation = next(
                (record for record in self._db.participations.values()
                 if record.id == participation_id),
                None,
            )
            if participation is None or not participation.grade_visible or participation.voided:
                return None
            student = self._db.students.get(participation.student_id)
            run = self._db.decision_runs.get(participation.decision_run_id)
            session = self._db.class_sessions.get(run.class_session_id) if run else None
            if session is None:
                return None
            course_id = session.course_id
            target_score = participation.score
            target_name = session.topic or "Participación"
        else:
            result = next(
                (record for record in self._db.evaluation_results.values()
                 if record.result_id == evaluation_result_id),
                None,
            )
            if result is None or not result.grade_visible:
                return None
            student = self._db.students.get(result.student_id)
            evaluation = self._db.evaluations.get(result.evaluation_id)
            if evaluation is None:
                return None
            course_id = evaluation.course_id
            target_score = result.score
            target_name = evaluation.title
        account = accounts.get(student.user_id) if student and student.user_id else None
        if (
            student is None or not student.active or account is None
            or account.id != student_user_id
        ):
            return None
        course = self._db.courses.get(course_id)
        if course is None:
            return None
        now = _utcnow()
        request = StudentReviewRequest(
            id=self._db.next_id("student_review_requests"),
            participation_id=participation_id,
            evaluation_result_id=evaluation_result_id,
            student_user_id=student_user_id,
            course_id=course_id,
            course_name=course.name,
            student_name=student.display_name,
            student_username=account.username,
            reason=reason,
            status="pending",
            target_name=target_name,
            target_score=target_score,
            resolution_comment=None,
            created_at=now,
            updated_at=now,
        )
        self._db.review_requests[request.id] = request
        return request

    def list_for_student(self, student_user_id: int) -> List[StudentReviewRequest]:
        return sorted(
            (request for request in self._db.review_requests.values()
             if request.student_user_id == student_user_id),
            key=lambda request: (request.created_at, request.id),
            reverse=True,
        )

    def list_by_course(self, course_id: int) -> List[StudentReviewRequest]:
        return sorted(
            (request for request in self._db.review_requests.values()
             if request.course_id == course_id),
            key=lambda request: (request.created_at, request.id),
            reverse=True,
        )

    def update_resolution(
        self,
        course_id: int,
        request_id: int,
        status: str,
        resolution_comment: Optional[str],
        revised_score: Optional[float],
    ) -> Optional[StudentReviewRequest]:
        request = self._db.review_requests.get(request_id)
        if request is None or request.course_id != course_id:
            return None
        target_score = request.target_score
        if revised_score is not None:
            target_score = revised_score
            if request.participation_id is not None:
                for key, participation in self._db.participations.items():
                    if participation.id == request.participation_id:
                        self._db.participations[key] = replace(
                            participation, score=revised_score
                        )
                        break
            elif request.evaluation_result_id is not None:
                for key, result in self._db.evaluation_results.items():
                    if result.result_id == request.evaluation_result_id:
                        self._db.evaluation_results[key] = replace(
                            result, score=revised_score
                        )
                        break
        updated = replace(
            request,
            status=status,
            target_score=target_score,
            resolution_comment=resolution_comment,
            updated_at=_utcnow(),
        )
        self._db.review_requests[request_id] = updated
        return updated


class InMemoryGroupPlanRepository(GroupPlanRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def create(
        self,
        course_id: int,
        name: str,
        max_group_size: int,
        groups: List[StudentGroup],
    ) -> CourseGroupPlan:
        plan = CourseGroupPlan(
            id=self._db.next_id("course_group_plans"),
            course_id=course_id,
            name=name,
            max_group_size=max_group_size,
            groups=groups,
            created_at=_utcnow(),
        )
        self._db.group_plans[plan.id] = plan
        return plan

    def get(self, plan_id: int) -> Optional[CourseGroupPlan]:
        return self._db.group_plans.get(plan_id)

    def list_by_course(self, course_id: int) -> List[CourseGroupPlan]:
        plans = [p for p in self._db.group_plans.values() if p.course_id == course_id]
        return sorted(plans, key=lambda p: (p.created_at, p.id), reverse=True)

    def update(
        self,
        plan_id: int,
        name: str,
        max_group_size: int,
        groups: List[StudentGroup],
    ) -> Optional[CourseGroupPlan]:
        plan = self._db.group_plans.get(plan_id)
        if plan is None:
            return None
        updated = replace(plan, name=name, max_group_size=max_group_size, groups=groups)
        self._db.group_plans[plan_id] = updated
        return updated

    def delete(self, plan_id: int) -> bool:
        return self._db.group_plans.pop(plan_id, None) is not None


class InMemoryGroupExpositionRepository(GroupExpositionRepository):
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def register_selected(
        self,
        course_id: int,
        group_name: str,
        member_ids: List[int],
        group_plan_id: Optional[int] = None,
        class_session_id: Optional[int] = None,
    ) -> SelectedGroupExposition:
        selected = SelectedGroupExposition(
            id=self._db.next_id("selected_group_expositions"),
            course_id=course_id,
            group_name=group_name,
            member_ids=list(member_ids),
            selected_at=_utcnow(),
            group_plan_id=group_plan_id,
            class_session_id=class_session_id,
        )
        self._db.selected_group_expositions[selected.id] = selected
        return selected

    def list_selected(self, course_id: int) -> List[SelectedGroupExposition]:
        recorded_ids = {
            item.selected_id
            for item in self._db.group_expositions.values()
            if item.course_id == course_id and item.selected_id is not None
        }
        selected = [
            item for item in self._db.selected_group_expositions.values()
            if item.course_id == course_id and item.id not in recorded_ids
        ]
        selected.sort(key=lambda item: (item.selected_at, item.id), reverse=True)
        return selected

    def _member_scores(
        self, members: List[GroupExpositionMemberEntry]
    ) -> List[GroupExpositionMemberScore]:
        scores = []
        for entry in members:
            student = self._db.students[entry.student_id]
            scores.append(
                GroupExpositionMemberScore(
                    student_id=entry.student_id,
                    external_ref=student.external_ref,
                    display_name=student.display_name,
                    present=entry.present,
                    score=entry.score,
                    position=entry.position,
                    comment=entry.comment,
                    final_score=entry.final_score,
                )
            )
        # Mismo orden que la versión SQL: con posición primero, luego el resto.
        return sorted(
            scores,
            key=lambda item: (item.position is None, item.position or 0),
        )

    def create(
        self,
        course_id: int,
        group_name: str,
        group_score: float,
        members: List[GroupExpositionMemberEntry],
        class_session_id: Optional[int] = None,
        group_plan_id: Optional[int] = None,
        plan_name: Optional[str] = None,
        comment: Optional[str] = None,
        duration_seconds: Optional[int] = None,
        event: str = "Formulación preliminar del problema",
        selected_id: Optional[int] = None,
    ) -> GroupExposition:
        now = _utcnow()
        exposition = GroupExposition(
            id=self._db.next_id("group_expositions"),
            course_id=course_id,
            group_name=group_name,
            group_score=group_score,
            created_at=now,
            updated_at=now,
            members=self._member_scores(members),
            class_session_id=class_session_id,
            group_plan_id=group_plan_id,
            plan_name=plan_name,
            comment=comment,
            duration_seconds=duration_seconds,
            event=event,
            selected_id=selected_id,
        )
        self._db.group_expositions[exposition.id] = exposition
        return exposition

    def get(self, exposition_id: int) -> Optional[GroupExposition]:
        return self._db.group_expositions.get(exposition_id)

    def update(
        self,
        exposition_id: int,
        group_score: float,
        members: List[GroupExpositionMemberEntry],
        comment: Optional[str] = None,
        duration_seconds: Optional[int] = None,
        event: str = "Formulación preliminar del problema",
    ) -> Optional[GroupExposition]:
        exposition = self._db.group_expositions.get(exposition_id)
        if exposition is None:
            return None
        updated = replace(
            exposition,
            group_score=group_score,
            members=self._member_scores(members),
            comment=comment,
            duration_seconds=duration_seconds,
            event=event,
            updated_at=_utcnow(),
        )
        self._db.group_expositions[exposition_id] = updated
        return updated

    def list_by_course(self, course_id: int, limit: int = 200) -> List[GroupExposition]:
        expositions = [
            item for item in self._db.group_expositions.values() if item.course_id == course_id
        ]
        expositions.sort(key=lambda item: (item.created_at, item.id), reverse=True)
        return expositions[:limit]

    def _effective_date(self, exposition: GroupExposition) -> date:
        if exposition.class_session_id is not None:
            session = self._db.class_sessions.get(exposition.class_session_id)
            if session is not None and session.session_date is not None:
                return session.session_date
        return exposition.created_at.date()

    def weekly_group_score_averages(
        self, course_id: int, start_on: date, end_on: date
    ) -> List[Tuple[int, date, float, int]]:
        grouped: Dict[Tuple[int, date], List[float]] = {}
        for exposition in self._db.group_expositions.values():
            if exposition.course_id != course_id:
                continue
            session_date = self._effective_date(exposition)
            if not start_on <= session_date <= end_on:
                continue
            for member in exposition.members:
                grouped.setdefault((member.student_id, session_date), []).append(
                    exposition.group_score
                )
        return [
            (student_id, session_date, sum(scores) / len(scores), len(scores))
            for (student_id, session_date), scores in grouped.items()
        ]

    def weekly_group_details(
        self, course_id: int, student_id: int, start_on: date, end_on: date
    ) -> List[Tuple[int, str, float, Optional[str], date, datetime, bool, Optional[float]]]:
        details = []
        for exposition in self._db.group_expositions.values():
            if exposition.course_id != course_id:
                continue
            session_date = self._effective_date(exposition)
            if not start_on <= session_date <= end_on:
                continue
            member = next(
                (item for item in exposition.members if item.student_id == student_id),
                None,
            )
            if member is not None:
                details.append(
                    (
                        exposition.id,
                        exposition.group_name,
                        exposition.group_score,
                        exposition.comment,
                        session_date,
                        exposition.created_at,
                        member.present,
                        member.score,
                    )
                )
        return sorted(details, key=lambda item: (item[4], item[5], item[0]))

    def detach_plan(self, plan_id: int) -> None:
        for exposition_id, exposition in list(self._db.group_expositions.items()):
            if exposition.group_plan_id == plan_id:
                self._db.group_expositions[exposition_id] = replace(
                    exposition, group_plan_id=None
                )

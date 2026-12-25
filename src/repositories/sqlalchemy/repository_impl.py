"""Implementaciones concretas de los repositorios, respaldadas por
SQLAlchemy. Este es el archivo donde se resuelve, en SQL real, la
recomendación central del asesor: "lectura con bloqueo + actualización
atómica dentro de una transacción".

Todas las clases reciben una `Session` de SQLAlchemy ya abierta (se la
inyecta `SqlAlchemyUnitOfWork`, ver `unit_of_work.py`) — ninguna abre su
propia conexión ni hace su propio commit: la transacción es
responsabilidad exclusiva de la Unit of Work.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from sqlalchemy import Date, cast, delete, exists, func, select, update
from sqlalchemy.orm import Session, load_only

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
    SelectedGroupExposition,
    Student,
    StudentAccount,
    StudentEvaluationHistory,
    EvaluationStudentRecord,
    StudentGroup,
    StudentParticipation,
    StudentReviewRequest,
    SyllabusEntry,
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
from src.repositories.sqlalchemy.models import (
    AcademicCycleORM,
    ClassSessionORM,
    CourseORM,
    CourseEvaluationORM,
    CourseGroupPlanORM,
    CourseMaterialORM,
    ExposureTimeSettingsORM,
    DecisionRunORM,
    GroupExpositionMemberScoreORM,
    GroupExpositionORM,
    SelectedGroupExpositionORM,
    QuickActivityORM,
    SelectionEventORM,
    TeacherCourseORM,
    SessionAttendanceORM,
    StudentORM,
    StudentStateORM,
    StudentParticipationORM,
    StudentEvaluationResultORM,
    StudentReviewRequestORM,
    RoleORM,
    UserORM,
    SyllabusEntryORM,
)


def _to_candidate(row: StudentStateORM) -> Candidate:
    return Candidate(
        student_id=row.student_id,
        alpha=row.alpha,
        beta=row.beta,
        n_present=row.n_present,
        n_selected=row.n_selected,
    )


def _to_student(row: StudentORM) -> Student:
    return Student(
        id=row.id,
        course_id=row.course_id,
        external_ref=row.external_ref,
        display_name=row.display_name,
        created_at=row.created_at,
        phone_number=row.phone_number,
        email=row.email,
        user_id=row.user_id,
        roster_number=row.roster_number,
        specialty=row.specialty,
        student_condition=row.student_condition,
        times_repeated=row.times_repeated,
        active=row.active,
    )


def _to_class_session(row: ClassSessionORM) -> ClassSession:
    return ClassSession(
        id=row.id,
        course_id=row.course_id,
        created_at=row.created_at,
        label=row.label,
        session_date=row.session_date,
        topic=row.topic,
    )


class SqlAlchemyCourseRepository(CourseRepository):
    # Tablas cuyos registros impiden eliminar un curso (HU-C4). La
    # configuración de tiempos de exposición y las asignaciones docentes no
    # cuentan como datos: se crean solas y se borran junto con el curso.
    _DEPENDENT_TABLES = (
        StudentORM,
        ClassSessionORM,
        SyllabusEntryORM,
        CourseMaterialORM,
        CourseEvaluationORM,
        CourseGroupPlanORM,
        GroupExpositionORM,
        StudentReviewRequestORM,
        QuickActivityORM,
    )

    def __init__(self, session: Session):
        self._session = session

    def _code_taken(
        self, code: str, cycle_id: Optional[int], exclude_id: Optional[int] = None
    ) -> bool:
        query = select(CourseORM.id).where(func.upper(CourseORM.code) == code.upper())
        if cycle_id is None:
            query = query.where(CourseORM.cycle_id.is_(None))
        else:
            query = query.where(CourseORM.cycle_id == cycle_id)
        if exclude_id is not None:
            query = query.where(CourseORM.id != exclude_id)
        return self._session.execute(query.limit(1)).scalar_one_or_none() is not None

    def create(
        self, name: str, cycle_id: Optional[int] = None, code: Optional[str] = None
    ) -> Course:
        if code and self._code_taken(code, cycle_id):
            raise DuplicateCourseCodeError(f"El código “{code}” ya existe en el ciclo.")
        row = CourseORM(name=name, cycle_id=cycle_id, code=code or None, enabled=True)
        self._session.add(row)
        self._session.flush()  # asigna row.id sin necesidad de commit
        return self._to_course(row)

    def get(self, course_id: int) -> Optional[Course]:
        row = self._session.get(CourseORM, course_id)
        if row is None:
            return None
        return self._to_course(row)

    def list_all(self) -> List[Course]:
        rows = self._session.execute(select(CourseORM).order_by(CourseORM.id)).scalars().all()
        return [self._to_course(row) for row in rows]

    def update(
        self,
        course_id: int,
        *,
        name: Optional[str] = None,
        code: Optional[str] = None,
        enabled: Optional[bool] = None,
        clear_code: bool = False,
    ) -> Optional[Course]:
        row = self._session.get(CourseORM, course_id)
        if row is None:
            return None
        if clear_code:
            row.code = None
        elif code is not None and code != row.code:
            if self._code_taken(code, row.cycle_id, exclude_id=row.id):
                raise DuplicateCourseCodeError(f"El código “{code}” ya existe en el ciclo.")
            row.code = code
        if name is not None:
            row.name = name
        if enabled is not None:
            row.enabled = enabled
        self._session.flush()
        return self._to_course(row)

    def count_associated_data(self, course_id: int) -> int:
        total = 0
        for model in self._DEPENDENT_TABLES:
            total += int(self._session.execute(
                select(func.count()).select_from(model).where(model.course_id == course_id)
            ).scalar_one())
        return total

    def delete(self, course_id: int) -> bool:
        row = self._session.get(CourseORM, course_id)
        if row is None:
            return False
        if self.count_associated_data(course_id):
            raise CourseInUseError(
                "El curso tiene datos asociados (matrícula, sesiones, materiales, "
                "evaluaciones o actividades): deshabilítalo para conservar su histórico."
            )
        self._session.execute(
            delete(ExposureTimeSettingsORM).where(ExposureTimeSettingsORM.course_id == course_id)
        )
        self._session.execute(
            delete(TeacherCourseORM).where(TeacherCourseORM.course_id == course_id)
        )
        self._session.delete(row)
        self._session.flush()
        return True

    def claim_roster_import(self, course_id: int) -> bool:
        result = self._session.execute(
            update(CourseORM)
            .where(
                CourseORM.id == course_id,
                CourseORM.cycle_id.is_not(None),
                CourseORM.roster_imported_at.is_(None),
            )
            .values(roster_imported_at=datetime.now(timezone.utc))
        )
        return result.rowcount == 1

    @staticmethod
    def _to_course(row: CourseORM) -> Course:
        return Course(
            id=row.id,
            name=row.name,
            created_at=row.created_at,
            cycle_id=row.cycle_id,
            roster_imported_at=row.roster_imported_at,
            code=row.code,
            enabled=True if row.enabled is None else bool(row.enabled),
        )


class SqlAlchemyExposureTimeSettingsRepository(ExposureTimeSettingsRepository):
    def __init__(self, session: Session):
        self._session = session

    def get_or_create(self, course_id: int) -> ExposureTimeSettings:
        row = self._session.get(ExposureTimeSettingsORM, course_id)
        if row is None:
            row = ExposureTimeSettingsORM(
                course_id=course_id,
                min_minutes=1,
                max_minutes=5,
                min_score=0,
                max_score=5,
            )
            self._session.add(row)
            self._session.flush()
        return self._to_settings(row)

    def update(
        self,
        course_id: int,
        min_minutes: int,
        max_minutes: int,
        min_score: float,
        max_score: float,
    ) -> ExposureTimeSettings:
        row = self._session.get(ExposureTimeSettingsORM, course_id)
        if row is None:
            row = ExposureTimeSettingsORM(
                course_id=course_id,
                min_minutes=min_minutes,
                max_minutes=max_minutes,
                min_score=min_score,
                max_score=max_score,
            )
            self._session.add(row)
        else:
            row.min_minutes = min_minutes
            row.max_minutes = max_minutes
            row.min_score = min_score
            row.max_score = max_score
            row.updated_at = datetime.now(timezone.utc)
        self._session.flush()
        return self._to_settings(row)

    @staticmethod
    def _to_settings(row: ExposureTimeSettingsORM) -> ExposureTimeSettings:
        return ExposureTimeSettings(
            course_id=row.course_id,
            min_minutes=row.min_minutes,
            max_minutes=row.max_minutes,
            min_score=row.min_score,
            max_score=row.max_score,
            updated_at=row.updated_at,
        )


class SqlAlchemyCourseMaterialRepository(CourseMaterialRepository):
    def __init__(self, session: Session):
        self._session = session

    @staticmethod
    def _to_material(row: CourseMaterialORM) -> CourseMaterial:
        return CourseMaterial(
            id=row.id,
            course_id=row.course_id,
            class_session_id=row.class_session_id,
            file_name=row.file_name,
            title=row.title,
            topic=row.topic,
            content_type=row.content_type,
            size_bytes=row.size_bytes,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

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
        row = CourseMaterialORM(
            course_id=course_id,
            class_session_id=class_session_id,
            file_name=file_name,
            title=title,
            topic=topic,
            content_type=content_type,
            size_bytes=size_bytes,
            file_data=file_data,
            extracted_text=extracted_text,
        )
        self._session.add(row)
        self._session.flush()
        return self._to_material(row)

    def get(self, course_id: int, material_id: int) -> Optional[CourseMaterial]:
        row = self._session.execute(
            select(
                CourseMaterialORM.id,
                CourseMaterialORM.course_id,
                CourseMaterialORM.class_session_id,
                CourseMaterialORM.file_name,
                CourseMaterialORM.title,
                CourseMaterialORM.topic,
                CourseMaterialORM.content_type,
                CourseMaterialORM.size_bytes,
                CourseMaterialORM.created_at,
                CourseMaterialORM.updated_at,
            ).where(
                CourseMaterialORM.course_id == course_id,
                CourseMaterialORM.id == material_id,
            )
        ).one_or_none()
        return CourseMaterial(**row._mapping) if row is not None else None

    def get_content(
        self, course_id: int, material_id: int
    ) -> Optional[CourseMaterialContent]:
        row = self._session.execute(
            select(
                CourseMaterialORM.file_name,
                CourseMaterialORM.content_type,
                CourseMaterialORM.file_data,
                CourseMaterialORM.extracted_text,
            ).where(
                CourseMaterialORM.course_id == course_id,
                CourseMaterialORM.id == material_id,
            )
        ).one_or_none()
        if row is None:
            return None
        return CourseMaterialContent(
            file_name=row.file_name,
            content_type=row.content_type,
            file_data=bytes(row.file_data),
            extracted_text=row.extracted_text,
        )

    def list_by_course(self, course_id: int) -> List[CourseMaterial]:
        rows = self._session.execute(
            select(
                CourseMaterialORM.id,
                CourseMaterialORM.course_id,
                CourseMaterialORM.class_session_id,
                CourseMaterialORM.file_name,
                CourseMaterialORM.title,
                CourseMaterialORM.topic,
                CourseMaterialORM.content_type,
                CourseMaterialORM.size_bytes,
                CourseMaterialORM.created_at,
                CourseMaterialORM.updated_at,
            )
            .where(CourseMaterialORM.course_id == course_id)
            .order_by(CourseMaterialORM.created_at.desc(), CourseMaterialORM.id.desc())
        ).all()
        return [CourseMaterial(**row._mapping) for row in rows]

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
        row = self._session.execute(
            select(CourseMaterialORM)
            .options(load_only(
                CourseMaterialORM.id,
                CourseMaterialORM.course_id,
                CourseMaterialORM.class_session_id,
                CourseMaterialORM.file_name,
                CourseMaterialORM.title,
                CourseMaterialORM.topic,
                CourseMaterialORM.content_type,
                CourseMaterialORM.size_bytes,
                CourseMaterialORM.created_at,
                CourseMaterialORM.updated_at,
            ))
            .where(
                CourseMaterialORM.course_id == course_id,
                CourseMaterialORM.id == material_id,
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        row.file_name = file_name
        row.content_type = content_type
        row.size_bytes = size_bytes
        row.file_data = file_data
        row.extracted_text = extracted_text
        row.updated_at = datetime.now(timezone.utc)
        self._session.flush()
        return self._to_material(row)

    def delete(self, course_id: int, material_id: int) -> bool:
        result = self._session.execute(
            delete(CourseMaterialORM).where(
                CourseMaterialORM.course_id == course_id,
                CourseMaterialORM.id == material_id,
            )
        )
        return result.rowcount == 1


class SqlAlchemyAcademicCycleRepository(AcademicCycleRepository):
    def __init__(self, session: Session):
        self._session = session

    def _name_taken(
        self, name: str, owner_teacher_id: Optional[int], exclude_id: Optional[int] = None
    ) -> bool:
        query = select(AcademicCycleORM.id).where(AcademicCycleORM.name == name)
        if owner_teacher_id is None:
            query = query.where(AcademicCycleORM.owner_teacher_id.is_(None))
        else:
            query = query.where(AcademicCycleORM.owner_teacher_id == owner_teacher_id)
        if exclude_id is not None:
            query = query.where(AcademicCycleORM.id != exclude_id)
        return self._session.execute(query.limit(1)).scalar_one_or_none() is not None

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
        row = AcademicCycleORM(
            name=name,
            starts_on=starts_on,
            ends_on=ends_on,
            enabled=True,
            owner_teacher_id=owner_teacher_id,
            specialty_id=specialty_id,
        )
        self._session.add(row)
        self._session.flush()
        return self._to_entity(row)

    def get(self, cycle_id: int) -> Optional[AcademicCycle]:
        row = self._session.get(AcademicCycleORM, cycle_id)
        return None if row is None else self._to_entity(row)

    def list_all(self) -> List[AcademicCycle]:
        rows = self._session.execute(
            select(AcademicCycleORM).order_by(AcademicCycleORM.id)
        ).scalars().all()
        return [self._to_entity(row) for row in rows]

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
        row = self._session.get(AcademicCycleORM, cycle_id)
        if row is None:
            return None
        if name is not None and name != row.name:
            if self._name_taken(name, row.owner_teacher_id, exclude_id=row.id):
                raise DuplicateAcademicCycleError(f"El ciclo “{name}” ya existe.")
            row.name = name
        if starts_on is not None:
            row.starts_on = starts_on
        if clear_ends_on:
            row.ends_on = None
        elif ends_on is not None:
            row.ends_on = ends_on
        if enabled is not None:
            row.enabled = enabled
        if specialty_id is not None:
            row.specialty_id = specialty_id
        self._session.flush()
        return self._to_entity(row)

    def count_courses(self, cycle_id: int) -> int:
        return int(self._session.execute(
            select(func.count(CourseORM.id)).where(CourseORM.cycle_id == cycle_id)
        ).scalar_one())

    def delete(self, cycle_id: int) -> bool:
        row = self._session.get(AcademicCycleORM, cycle_id)
        if row is None:
            return False
        if self.count_courses(cycle_id):
            raise AcademicCycleInUseError(
                "El ciclo tiene cursos asociados: deshabilítalo para conservar su histórico."
            )
        self._session.delete(row)
        self._session.flush()
        return True

    def _to_entity(self, row: AcademicCycleORM) -> AcademicCycle:
        return AcademicCycle(
            id=row.id,
            name=row.name,
            created_at=self._utc(row.created_at),
            starts_on=row.starts_on,
            ends_on=row.ends_on,
            enabled=True if row.enabled is None else bool(row.enabled),
            owner_teacher_id=row.owner_teacher_id,
            specialty_id=row.specialty_id,
        )

    @staticmethod
    def _utc(value: datetime) -> datetime:
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


class SqlAlchemyStudentAccountRepository(StudentAccountRepository):
    def __init__(self, session: Session):
        self._session = session

    def get_by_email(self, email: str) -> Optional[StudentAccount]:
        row = self._session.execute(
            select(UserORM).where(func.lower(UserORM.email) == email.lower())
        ).scalar_one_or_none()
        if row is None:
            return None
        return StudentAccount(
            id=row.id,
            username=row.username,
            full_name=row.full_name,
            email=row.email,
            role=row.role.name,
            active=row.active,
        )

    def get_by_username(self, username: str) -> Optional[StudentAccount]:
        row = self._session.execute(
            select(UserORM).where(UserORM.username == username)
        ).scalar_one_or_none()
        if row is None:
            return None
        return StudentAccount(
            id=row.id,
            username=row.username,
            full_name=row.full_name,
            email=row.email,
            role=row.role.name,
            active=row.active,
        )

    def update_username(self, account_id: int, username: str) -> StudentAccount:
        row = self._session.get(UserORM, account_id)
        if row is None:
            raise LookupError(f"Cuenta de estudiante {account_id} no encontrada.")
        row.username = username
        self._session.flush()
        return StudentAccount(
            id=row.id,
            username=row.username,
            full_name=row.full_name,
            email=row.email,
            role=row.role.name,
            active=row.active,
        )

    def has_enrollments_outside_course(self, account_id: int, course_id: int) -> bool:
        return self._session.execute(
            select(StudentORM.id)
            .where(StudentORM.user_id == account_id, StudentORM.course_id != course_id)
            .limit(1)
        ).first() is not None

    def create_student(
        self, username: str, full_name: str, email: Optional[str], password_hash: str,
        temp_password_expires_at: Optional[datetime] = None,
    ) -> StudentAccount:
        role_id = self._session.execute(
            select(RoleORM.id).where(RoleORM.name == "estudiante")
        ).scalar_one()
        row = UserORM(
            username=username,
            full_name=full_name,
            email=email,
            password_hash=password_hash,
            must_change_password=True,
            temp_password_expires_at=temp_password_expires_at,
            role_id=role_id,
        )
        self._session.add(row)
        self._session.flush()
        if email:
            self._session.execute(
                update(StudentORM)
                .where(func.lower(StudentORM.email) == email.lower())
                .values(user_id=row.id)
            )
        return StudentAccount(
            id=row.id,
            username=row.username,
            full_name=row.full_name,
            email=row.email,
            role="estudiante",
            active=row.active,
        )


class SqlAlchemyStudentRepository(StudentRepository):
    def __init__(self, session: Session):
        self._session = session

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
        existing = self._session.execute(
            select(StudentORM).where(
                StudentORM.course_id == course_id,
                StudentORM.external_ref == external_ref,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return _to_student(existing)

        row = StudentORM(
            course_id=course_id,
            external_ref=external_ref,
            display_name=display_name,
            phone_number=phone_number,
            email=email,
            user_id=user_id,
            roster_number=roster_number,
            specialty=specialty,
            student_condition=student_condition,
            times_repeated=times_repeated,
        )
        self._session.add(row)
        self._session.flush()  # necesitamos row.id antes de crear el estado

        state = StudentStateORM(student_id=row.id, alpha=alpha_init, beta=beta_init)
        self._session.add(state)
        self._session.flush()

        return _to_student(row)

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
        existing = self._session.execute(
            select(StudentORM).where(
                StudentORM.course_id == course_id,
                StudentORM.external_ref == external_ref,
            )
        ).scalar_one_or_none()
        if existing is None:
            return self.get_or_create(
                course_id, external_ref, display_name, alpha_init, beta_init,
                phone_number, email, user_id, roster_number, specialty,
                student_condition, times_repeated,
            ), "created"
        changed = (
            existing.display_name != display_name
            or not existing.active
            or any(
                value is not None and getattr(existing, field) != value
                for field, value in (
                    ("phone_number", phone_number), ("email", email), ("user_id", user_id),
                    ("roster_number", roster_number), ("specialty", specialty),
                    ("student_condition", student_condition), ("times_repeated", times_repeated),
                )
            )
        )
        if not changed:
            return _to_student(existing), "unchanged"
        existing.display_name = display_name
        existing.active = True
        if phone_number is not None:
            existing.phone_number = phone_number
        if email is not None:
            existing.email = email
        for field, value in (
            ("user_id", user_id), ("roster_number", roster_number), ("specialty", specialty),
            ("student_condition", student_condition), ("times_repeated", times_repeated),
        ):
            if value is not None:
                setattr(existing, field, value)
        self._session.flush()
        return _to_student(existing), "updated"

    def update(
        self,
        student_id: int,
        external_ref: Optional[str] = None,
        display_name: Optional[str] = None,
        active: Optional[bool] = None,
        phone_number: Optional[str] = None,
        email: Optional[str] = None,
    ) -> Optional[Student]:
        row = self._session.get(StudentORM, student_id)
        if row is None:
            return None
        if external_ref is not None and external_ref != row.external_ref:
            clash = self._session.execute(
                select(StudentORM.id).where(
                    StudentORM.course_id == row.course_id,
                    StudentORM.external_ref == external_ref,
                    StudentORM.id != row.id,
                )
            ).first()
            if clash is not None:
                raise DuplicateStudentError(
                    f"Ya existe un estudiante con el código {external_ref!r} en este curso."
                )
            row.external_ref = external_ref
        if display_name is not None:
            row.display_name = display_name
        if active is not None:
            row.active = active
        if phone_number is not None:
            row.phone_number = phone_number or None
        if email is not None:
            row.email = email or None
        self._session.flush()
        return _to_student(row)

    def get(self, student_id: int) -> Optional[Student]:
        row = self._session.get(StudentORM, student_id)
        return _to_student(row) if row is not None else None

    def list_by_course(self, course_id: int, include_inactive: bool = False) -> List[Student]:
        stmt = select(StudentORM).where(StudentORM.course_id == course_id)
        if not include_inactive:
            stmt = stmt.where(StudentORM.active.is_(True))
        rows = self._session.execute(stmt.order_by(StudentORM.id)).scalars().all()
        return [_to_student(r) for r in rows]


class SqlAlchemyStudentStateRepository(StudentStateRepository):
    def __init__(self, session: Session):
        self._session = session

    def get_candidates_for_update(self, student_ids: Sequence[int]) -> List[Candidate]:
        if not student_ids:
            return []
        # `.with_for_update()` compila a `SELECT ... FOR UPDATE`. En
        # PostgreSQL/MySQL esto toma un bloqueo de escritura sobre esas
        # filas exactas hasta el commit/rollback de la transacción
        # actual: cualquier otra transacción que intente leer estas
        # mismas filas con FOR UPDATE (o escribirlas) espera hasta que
        # esta termine. Así se evita que dos decisiones de selección
        # concurrentes sobre el mismo estudiante lean el mismo alpha/beta
        # "viejo" y una de las dos actualizaciones se pierda.
        #
        # Nota sobre SQLite (el motor por defecto de este proyecto para
        # desarrollo local): SQLite no soporta bloqueo por fila -- ya
        # serializa toda la base de datos a nivel de archivo en cuanto
        # una transacción escribe. `with_for_update()` es entonces un
        # no-op inofensivo ahí, pero la garantía de "no lost updates" se
        # mantiene igual (de forma más burda, bloqueando todo en vez de
        # solo las filas relevantes). En PostgreSQL sí se obtiene el
        # bloqueo fino por fila. Ver el README, sección "Concurrencia y
        # elección de base de datos".
        stmt = (
            select(StudentStateORM)
            .where(StudentStateORM.student_id.in_(student_ids))
            .with_for_update()
        )
        rows = self._session.execute(stmt).scalars().all()
        return [_to_candidate(r) for r in rows]

    def get_candidates_readonly(self, student_ids: Sequence[int]) -> List[Candidate]:
        if not student_ids:
            return []
        stmt = select(StudentStateORM).where(StudentStateORM.student_id.in_(student_ids))
        rows = self._session.execute(stmt).scalars().all()
        return [_to_candidate(r) for r in rows]

    def get_all_candidates_for_course(self, course_id: int) -> List[Candidate]:
        stmt = (
            select(StudentStateORM)
            .join(StudentORM, StudentORM.id == StudentStateORM.student_id)
            .where(StudentORM.course_id == course_id)
        )
        rows = self._session.execute(stmt).scalars().all()
        return [_to_candidate(r) for r in rows]

    def apply_updates(
        self,
        generic_updates: List[GenericCountersUpdate],
        posterior_updates: List[PosteriorUpdate],
    ) -> None:
        posterior_by_id: Dict[int, PosteriorUpdate] = {u.student_id: u for u in posterior_updates}

        for g in generic_updates:
            p = posterior_by_id.get(g.student_id)
            delta_alpha = p.delta_alpha if p else 0.0
            delta_beta = p.delta_beta if p else 0.0

            # ESTA es la actualización atómica: `alpha = alpha + delta`
            # se resuelve enteramente en el motor de base de datos, en
            # una sola sentencia SQL, sin pasar por un ciclo
            # "leer valor en Python -> sumar -> escribir valor". Ese
            # ciclo es exactamente lo que produce "lost updates" cuando
            # dos transacciones lo hacen al mismo tiempo sobre el mismo
            # valor leído. Combinado con el bloqueo de
            # `get_candidates_for_update`, esto hace que toda la
            # secuencia lectura -> decisión -> escritura sea segura bajo
            # concurrencia.
            stmt = (
                update(StudentStateORM)
                .where(StudentStateORM.student_id == g.student_id)
                .values(
                    n_present=StudentStateORM.n_present + (1 if g.present else 0),
                    n_selected=StudentStateORM.n_selected + (1 if g.selected else 0),
                    alpha=StudentStateORM.alpha + delta_alpha,
                    beta=StudentStateORM.beta + delta_beta,
                )
            )
            self._session.execute(stmt)


class SqlAlchemyClassSessionRepository(ClassSessionRepository):
    def __init__(self, session: Session):
        self._session = session

    def create(
        self,
        course_id: int,
        label: Optional[str] = None,
        session_date: Optional[date] = None,
        topic: Optional[str] = None,
    ) -> ClassSession:
        row = ClassSessionORM(
            course_id=course_id,
            label=label,
            session_date=session_date or datetime.now(timezone.utc).date(),
            topic=topic,
        )
        self._session.add(row)
        self._session.flush()
        return _to_class_session(row)

    def get(self, class_session_id: int) -> Optional[ClassSession]:
        row = self._session.get(ClassSessionORM, class_session_id)
        return _to_class_session(row) if row is not None else None

    def list_by_course(self, course_id: int) -> List[ClassSession]:
        rows = self._session.execute(
            select(ClassSessionORM)
            .where(ClassSessionORM.course_id == course_id)
            .order_by(ClassSessionORM.id.desc())
        ).scalars().all()
        return [_to_class_session(r) for r in rows]


class SqlAlchemySyllabusRepository(SyllabusRepository):
    def __init__(self, session: Session):
        self._session = session

    @staticmethod
    def _to_entry(row: SyllabusEntryORM) -> SyllabusEntry:
        return SyllabusEntry(
            id=row.id, course_id=row.course_id, session_date=row.session_date, topic=row.topic
        )

    def upsert(self, course_id: int, session_date: date, topic: str) -> SyllabusEntry:
        row = self._session.execute(
            select(SyllabusEntryORM).where(
                SyllabusEntryORM.course_id == course_id,
                SyllabusEntryORM.session_date == session_date,
            )
        ).scalar_one_or_none()
        if row is None:
            row = SyllabusEntryORM(course_id=course_id, session_date=session_date, topic=topic)
            self._session.add(row)
        else:
            row.topic = topic
        self._session.flush()
        return self._to_entry(row)

    def get_topic_for_date(self, course_id: int, session_date: date) -> Optional[str]:
        return self._session.execute(
            select(SyllabusEntryORM.topic).where(
                SyllabusEntryORM.course_id == course_id,
                SyllabusEntryORM.session_date == session_date,
            )
        ).scalar_one_or_none()

    def list_by_course(self, course_id: int) -> List[SyllabusEntry]:
        rows = self._session.execute(
            select(SyllabusEntryORM)
            .where(SyllabusEntryORM.course_id == course_id)
            .order_by(SyllabusEntryORM.session_date)
        ).scalars().all()
        return [self._to_entry(r) for r in rows]


class SqlAlchemyAttendanceRepository(AttendanceRepository):
    def __init__(self, session: Session):
        self._session = session

    def set_many(self, class_session_id: int, present_by_student: Dict[int, bool]) -> None:
        if not present_by_student:
            return
        existing = {
            r.student_id: r
            for r in self._session.execute(
                select(SessionAttendanceORM).where(
                    SessionAttendanceORM.class_session_id == class_session_id,
                    SessionAttendanceORM.student_id.in_(list(present_by_student)),
                )
            ).scalars()
        }
        for student_id, present in present_by_student.items():
            row = existing.get(student_id)
            if row is None:
                self._session.add(
                    SessionAttendanceORM(
                        class_session_id=class_session_id, student_id=student_id, present=bool(present)
                    )
                )
            else:
                row.present = bool(present)
        self._session.flush()

    def list_for_session(self, class_session_id: int) -> List[AttendanceRecord]:
        rows = self._session.execute(
            select(SessionAttendanceORM)
            .where(SessionAttendanceORM.class_session_id == class_session_id)
            .order_by(SessionAttendanceORM.student_id)
        ).scalars().all()
        return [
            AttendanceRecord(
                class_session_id=r.class_session_id, student_id=r.student_id, present=r.present
            )
            for r in rows
        ]

    def present_ids(self, class_session_id: int) -> List[int]:
        return [r.student_id for r in self.list_for_session(class_session_id) if r.present]


class SqlAlchemyDecisionRunRepository(DecisionRunRepository):
    def __init__(self, session: Session):
        self._session = session

    def create(
        self,
        class_session_id: int,
        method_name: str,
        k_requested: int,
        k_selected: int,
        request_id: Optional[str],
    ) -> DecisionRun:
        row = DecisionRunORM(
            class_session_id=class_session_id,
            method_name=method_name,
            k_requested=k_requested,
            k_selected=k_selected,
            request_id=request_id,
        )
        self._session.add(row)
        self._session.flush()
        return DecisionRun(
            id=row.id,
            class_session_id=row.class_session_id,
            method_name=row.method_name,
            k_requested=row.k_requested,
            k_selected=row.k_selected,
            created_at=row.created_at,
            request_id=row.request_id,
        )

    def find_by_request(self, class_session_id: int, request_id: str):
        row = self._session.execute(
            select(DecisionRunORM)
            .where(
                DecisionRunORM.class_session_id == class_session_id,
                DecisionRunORM.request_id == request_id,
            )
            .order_by(DecisionRunORM.id)
            .limit(1)
        ).scalar_one_or_none()
        if row is None:
            return None
        events = self._session.execute(
            select(SelectionEventORM.student_id, SelectionEventORM.selected)
            .where(SelectionEventORM.decision_run_id == row.id)
            .order_by(SelectionEventORM.id)
        ).all()
        return (
            self.get(row.id),
            [student_id for student_id, _ in events],
            [student_id for student_id, selected in events if selected],
        )

    def get(self, decision_run_id: int) -> Optional[DecisionRun]:
        row = self._session.get(DecisionRunORM, decision_run_id)
        if row is None:
            return None
        return DecisionRun(
            id=row.id,
            class_session_id=row.class_session_id,
            method_name=row.method_name,
            k_requested=row.k_requested,
            k_selected=row.k_selected,
            created_at=row.created_at,
            request_id=row.request_id,
        )


class SqlAlchemyEventRepository(EventRepository):
    def __init__(self, session: Session):
        self._session = session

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
            row = SelectionEventORM(
                decision_run_id=decision_run_id,
                student_id=student_id,
                present=True,
                selected=student_id in selected_set,
                alpha_before=before.alpha,
                beta_before=before.beta,
                alpha_after=before.alpha + delta_alpha,
                beta_after=before.beta + delta_beta,
            )
            self._session.add(row)

    def history_for_student(self, student_id: int, limit: int = 100) -> List[SelectionEventRecord]:
        stmt = (
            select(SelectionEventORM)
            .where(SelectionEventORM.student_id == student_id)
            .order_by(SelectionEventORM.created_at.desc())
            .limit(limit)
        )
        rows = self._session.execute(stmt).scalars().all()
        return [
            SelectionEventRecord(
                id=r.id,
                decision_run_id=r.decision_run_id,
                student_id=r.student_id,
                present=r.present,
                selected=r.selected,
                alpha_before=r.alpha_before,
                beta_before=r.beta_before,
                alpha_after=r.alpha_after,
                beta_after=r.beta_after,
                created_at=r.created_at,
            )
            for r in rows
        ]


class SqlAlchemyParticipationRepository(ParticipationRepository):
    def __init__(self, session: Session):
        self._session = session

    @staticmethod
    def _to_participation(row: StudentParticipationORM, student: StudentORM) -> StudentParticipation:
        return StudentParticipation(
            id=row.id,
            decision_run_id=row.decision_run_id,
            student_id=row.student_id,
            score=row.score,
            present=row.present,
            created_at=row.created_at,
            external_ref=student.external_ref,
            display_name=student.display_name,
            difficulty=row.difficulty,
            grade_visible=row.grade_visible,
            question=row.question,
            comment=row.comment,
            voided=row.voided,
        )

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
        decision_exists = self._session.execute(
            select(DecisionRunORM.id)
            .join(ClassSessionORM, DecisionRunORM.class_session_id == ClassSessionORM.id)
            .where(
                DecisionRunORM.id == decision_run_id,
                ClassSessionORM.course_id == course_id,
            )
        ).scalar_one_or_none()
        if decision_exists is None:
            raise ParticipationDecisionNotFoundError(
                f"La decisión {decision_run_id} no existe en el curso {course_id}."
            )

        selected_ids = set(
            self._session.execute(
                select(SelectionEventORM.student_id).where(
                    SelectionEventORM.decision_run_id == decision_run_id,
                    SelectionEventORM.selected.is_(True),
                )
            ).scalars()
        )
        submitted_ids = set(score_and_presence_by_student)
        # H-030 (defensa adicional): solo se califican estudiantes del curso.
        foreign = self._session.execute(
            select(StudentORM.id).where(
                StudentORM.id.in_(list(submitted_ids)), StudentORM.course_id != course_id
            )
        ).first() if submitted_ids else None
        if foreign is not None:
            raise InvalidParticipationStudentError(
                "Algún estudiante no pertenece al curso de esta decisión."
            )
        if submitted_ids != selected_ids:
            raise InvalidParticipationStudentError(
                "Registra exactamente a todos los estudiantes seleccionados en esta decisión."
            )

        existing_rows = {
            row.student_id: row
            for row in self._session.execute(
                select(StudentParticipationORM).where(
                    StudentParticipationORM.decision_run_id == decision_run_id,
                    StudentParticipationORM.student_id.in_(list(score_and_presence_by_student)),
                )
            ).scalars()
        }
        for student_id, (score, present) in score_and_presence_by_student.items():
            question, comment, difficulty, grade_visible = details_by_student.get(
                student_id, (None, None, 3, False)
            )
            row = existing_rows.get(student_id)
            if row is None:
                row = StudentParticipationORM(
                    decision_run_id=decision_run_id,
                    student_id=student_id,
                    score=score,
                    present=present,
                    difficulty=difficulty,
                    grade_visible=grade_visible,
                    question=question,
                    comment=comment,
                )
                self._session.add(row)
            else:
                row.score = score
                row.present = present
                row.difficulty = difficulty
                row.grade_visible = grade_visible
                row.question = question
                row.comment = comment

        self._session.flush()
        return self._rows_for_decision(decision_run_id, list(score_and_presence_by_student))

    def _rows_for_decision(
        self, decision_run_id: int, student_ids: List[int]
    ) -> List[StudentParticipation]:
        rows = self._session.execute(
            select(StudentParticipationORM, StudentORM)
            .join(StudentORM, StudentORM.id == StudentParticipationORM.student_id)
            .where(
                StudentParticipationORM.decision_run_id == decision_run_id,
                StudentParticipationORM.student_id.in_(student_ids),
            )
            .order_by(StudentParticipationORM.student_id)
        ).all()
        return [self._to_participation(participation, student) for participation, student in rows]

    def list_by_course(self, course_id: int, limit: int = 200) -> List[StudentParticipation]:
        rows = self._session.execute(
            select(StudentParticipationORM, StudentORM)
            .join(StudentORM, StudentORM.id == StudentParticipationORM.student_id)
            .join(DecisionRunORM, DecisionRunORM.id == StudentParticipationORM.decision_run_id)
            .join(ClassSessionORM, ClassSessionORM.id == DecisionRunORM.class_session_id)
            .where(ClassSessionORM.course_id == course_id)
            .order_by(StudentParticipationORM.created_at.desc(), StudentParticipationORM.id.desc())
            .limit(limit)
        ).all()
        return [self._to_participation(participation, student) for participation, student in rows]

    def set_grade_visibility(
        self, course_id: int, participation_id: int, visible: bool
    ) -> Optional[StudentParticipation]:
        row = self._session.execute(
            select(StudentParticipationORM, StudentORM)
            .join(StudentORM, StudentORM.id == StudentParticipationORM.student_id)
            .join(
                DecisionRunORM,
                DecisionRunORM.id == StudentParticipationORM.decision_run_id,
            )
            .join(ClassSessionORM, ClassSessionORM.id == DecisionRunORM.class_session_id)
            .where(
                StudentParticipationORM.id == participation_id,
                ClassSessionORM.course_id == course_id,
            )
        ).first()
        if row is None:
            return None
        participation, student = row
        participation.grade_visible = visible
        self._session.flush()
        return self._to_participation(participation, student)

    def set_comment(
        self, course_id: int, participation_id: int, comment: Optional[str]
    ) -> Optional[StudentParticipation]:
        row = self._session.execute(
            select(StudentParticipationORM, StudentORM)
            .join(StudentORM, StudentORM.id == StudentParticipationORM.student_id)
            .join(DecisionRunORM, DecisionRunORM.id == StudentParticipationORM.decision_run_id)
            .join(ClassSessionORM, ClassSessionORM.id == DecisionRunORM.class_session_id)
            .where(
                StudentParticipationORM.id == participation_id,
                ClassSessionORM.course_id == course_id,
            )
        ).first()
        if row is None:
            return None
        participation, student = row
        participation.comment = comment
        self._session.flush()
        return self._to_participation(participation, student)

    def set_voided(
        self, course_id: int, participation_id: int, voided: bool
    ) -> Optional[StudentParticipation]:
        row = self._session.execute(
            select(StudentParticipationORM, StudentORM)
            .join(StudentORM, StudentORM.id == StudentParticipationORM.student_id)
            .join(DecisionRunORM, DecisionRunORM.id == StudentParticipationORM.decision_run_id)
            .join(ClassSessionORM, ClassSessionORM.id == DecisionRunORM.class_session_id)
            .where(
                StudentParticipationORM.id == participation_id,
                ClassSessionORM.course_id == course_id,
            )
        ).first()
        if row is None:
            return None
        participation, student = row
        participation.voided = voided
        self._session.flush()
        return self._to_participation(participation, student)

    def weekly_score_averages(
        self, course_id: int, start_on: date, end_on: date
    ) -> List[Tuple[int, date, float, int]]:
        rows = self._session.execute(
            select(
                StudentParticipationORM.student_id,
                ClassSessionORM.session_date,
                func.avg(StudentParticipationORM.score),
                func.count(StudentParticipationORM.id),
            )
            .join(DecisionRunORM, DecisionRunORM.id == StudentParticipationORM.decision_run_id)
            .join(ClassSessionORM, ClassSessionORM.id == DecisionRunORM.class_session_id)
            .where(
                ClassSessionORM.course_id == course_id,
                ClassSessionORM.session_date >= start_on,
                ClassSessionORM.session_date <= end_on,
                StudentParticipationORM.voided.is_(False),
            )
            .group_by(StudentParticipationORM.student_id, ClassSessionORM.session_date)
        ).all()
        return [
            (student_id, session_date, float(average), int(count))
            for student_id, session_date, average, count in rows
            if session_date is not None
        ]

    def weekly_details(
        self, course_id: int, student_id: int, start_on: date, end_on: date
    ) -> List[Tuple[StudentParticipation, date, datetime]]:
        rows = self._session.execute(
            select(StudentParticipationORM, StudentORM, ClassSessionORM, DecisionRunORM)
            .join(StudentORM, StudentORM.id == StudentParticipationORM.student_id)
            .join(DecisionRunORM, DecisionRunORM.id == StudentParticipationORM.decision_run_id)
            .join(ClassSessionORM, ClassSessionORM.id == DecisionRunORM.class_session_id)
            .where(
                ClassSessionORM.course_id == course_id,
                StudentParticipationORM.student_id == student_id,
                ClassSessionORM.session_date >= start_on,
                ClassSessionORM.session_date <= end_on,
                StudentParticipationORM.voided.is_(False),
            )
            .order_by(DecisionRunORM.created_at.asc(), StudentParticipationORM.id.asc())
        ).all()
        return [
            (self._to_participation(participation, student), session.session_date, run.created_at)
            for participation, student, session, run in rows
            if session.session_date is not None
        ]


class SqlAlchemyCourseEvaluationRepository(CourseEvaluationRepository):
    def __init__(self, session: Session):
        self._session = session

    @staticmethod
    def _to_evaluation(row: CourseEvaluationORM) -> CourseEvaluation:
        return CourseEvaluation(
            id=row.id,
            course_id=row.course_id,
            title=row.title,
            created_at=row.created_at,
        )

    @staticmethod
    def _to_student_record(
        student: StudentORM,
        result: Optional[StudentEvaluationResultORM],
        evaluation_id: int,
    ) -> EvaluationStudentRecord:
        return EvaluationStudentRecord(
            result_id=result.id if result else None,
            evaluation_id=evaluation_id,
            student_id=student.id,
            external_ref=student.external_ref,
            display_name=student.display_name,
            score=result.score if result else None,
            feedback=result.feedback if result else None,
            grade_visible=result.grade_visible if result else False,
        )

    def create(self, course_id: int, title: str) -> CourseEvaluation:
        row = CourseEvaluationORM(course_id=course_id, title=title)
        self._session.add(row)
        self._session.flush()
        return self._to_evaluation(row)

    def list_by_course(self, course_id: int) -> List[CourseEvaluation]:
        rows = self._session.execute(
            select(CourseEvaluationORM)
            .where(CourseEvaluationORM.course_id == course_id)
            .order_by(CourseEvaluationORM.created_at.desc(), CourseEvaluationORM.id.desc())
        ).scalars()
        return [self._to_evaluation(row) for row in rows]

    def list_students(
        self, course_id: int, evaluation_id: int
    ) -> Optional[List[EvaluationStudentRecord]]:
        exists = self._session.execute(
            select(CourseEvaluationORM.id).where(
                CourseEvaluationORM.id == evaluation_id,
                CourseEvaluationORM.course_id == course_id,
            )
        ).scalar_one_or_none()
        if exists is None:
            return None
        rows = self._session.execute(
            select(StudentORM, StudentEvaluationResultORM)
            .outerjoin(
                StudentEvaluationResultORM,
                (StudentEvaluationResultORM.student_id == StudentORM.id)
                & (StudentEvaluationResultORM.evaluation_id == evaluation_id),
            )
            .where(StudentORM.course_id == course_id, StudentORM.active.is_(True))
            .order_by(StudentORM.display_name, StudentORM.id)
        ).all()
        return [
            self._to_student_record(student, result, evaluation_id)
            for student, result in rows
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
        valid = self._session.execute(
            select(StudentORM.id)
            .join(
                CourseEvaluationORM,
                CourseEvaluationORM.course_id == StudentORM.course_id,
            )
            .where(
                CourseEvaluationORM.id == evaluation_id,
                CourseEvaluationORM.course_id == course_id,
                StudentORM.id == student_id,
                StudentORM.active.is_(True),
            )
        ).scalar_one_or_none()
        if valid is None:
            return None
        result = self._session.execute(
            select(StudentEvaluationResultORM).where(
                StudentEvaluationResultORM.evaluation_id == evaluation_id,
                StudentEvaluationResultORM.student_id == student_id,
            )
        ).scalar_one_or_none()
        if result is None:
            result = StudentEvaluationResultORM(
                evaluation_id=evaluation_id,
                student_id=student_id,
                score=score,
                feedback=feedback,
                grade_visible=grade_visible,
            )
            self._session.add(result)
        else:
            result.score = score
            result.feedback = feedback
            result.grade_visible = grade_visible
        self._session.flush()
        student = self._session.get(StudentORM, student_id)
        return self._to_student_record(student, result, evaluation_id)

    def list_for_student(self, student_user_id: int) -> List[StudentEvaluationHistory]:
        rows = self._session.execute(
            select(
                StudentEvaluationResultORM,
                CourseEvaluationORM,
                CourseORM.name,
            )
            .join(
                CourseEvaluationORM,
                CourseEvaluationORM.id == StudentEvaluationResultORM.evaluation_id,
            )
            .join(CourseORM, CourseORM.id == CourseEvaluationORM.course_id)
            .join(StudentORM, StudentORM.id == StudentEvaluationResultORM.student_id)
            .where(
                StudentORM.user_id == student_user_id,
                StudentORM.active.is_(True),
                StudentEvaluationResultORM.grade_visible.is_(True),
            )
            .order_by(CourseEvaluationORM.created_at.desc(), CourseEvaluationORM.id.desc())
        ).all()
        return [
            StudentEvaluationHistory(
                result_id=result.id,
                evaluation_id=evaluation.id,
                course_id=evaluation.course_id,
                course_name=course_name,
                title=evaluation.title,
                score=result.score,
                feedback=result.feedback,
                created_at=evaluation.created_at,
            )
            for result, evaluation, course_name in rows
        ]


class SqlAlchemyStudentReviewRequestRepository(StudentReviewRequestRepository):
    def __init__(self, session: Session):
        self._session = session

    def _request_query(self):
        return (
            select(
                StudentReviewRequestORM,
                CourseORM.name,
                StudentORM.display_name,
                UserORM.username,
                func.coalesce(ClassSessionORM.topic, CourseEvaluationORM.title, "Participación"),
                func.coalesce(
                    StudentParticipationORM.score, StudentEvaluationResultORM.score
                ),
            )
            .join(CourseORM, CourseORM.id == StudentReviewRequestORM.course_id)
            .outerjoin(
                StudentParticipationORM,
                StudentParticipationORM.id == StudentReviewRequestORM.participation_id,
            )
            .outerjoin(
                DecisionRunORM,
                DecisionRunORM.id == StudentParticipationORM.decision_run_id,
            )
            .outerjoin(ClassSessionORM, ClassSessionORM.id == DecisionRunORM.class_session_id)
            .outerjoin(
                StudentEvaluationResultORM,
                StudentEvaluationResultORM.id == StudentReviewRequestORM.evaluation_result_id,
            )
            .outerjoin(
                CourseEvaluationORM,
                CourseEvaluationORM.id == StudentEvaluationResultORM.evaluation_id,
            )
            .join(
                StudentORM,
                StudentORM.id == func.coalesce(
                    StudentParticipationORM.student_id,
                    StudentEvaluationResultORM.student_id,
                ),
            )
            .outerjoin(UserORM, UserORM.id == StudentORM.user_id)
        )

    @staticmethod
    def _to_entity(row) -> StudentReviewRequest:
        (
            request,
            course_name,
            student_name,
            student_username,
            target_name,
            target_score,
        ) = row
        return StudentReviewRequest(
            id=request.id,
            participation_id=request.participation_id,
            evaluation_result_id=request.evaluation_result_id,
            student_user_id=request.student_user_id,
            course_id=request.course_id,
            course_name=course_name,
            student_name=student_name,
            student_username=student_username or "",
            reason=request.reason,
            status=request.status,
            target_name=target_name or "Evaluación",
            target_score=target_score,
            resolution_comment=request.resolution_comment,
            created_at=request.created_at,
            updated_at=request.updated_at,
        )

    def has_open_request(
        self, student_user_id: int, participation_id: Optional[int], evaluation_result_id: Optional[int]
    ) -> bool:
        query = select(StudentReviewRequestORM.id).where(
            StudentReviewRequestORM.student_user_id == student_user_id,
            StudentReviewRequestORM.status.in_(("pending", "in_review")),
        )
        if participation_id is not None:
            query = query.where(StudentReviewRequestORM.participation_id == participation_id)
        else:
            query = query.where(StudentReviewRequestORM.evaluation_result_id == evaluation_result_id)
        return self._session.execute(query.limit(1)).first() is not None

    def create_for_visible_target(
        self,
        student_user_id: int,
        participation_id: Optional[int],
        evaluation_result_id: Optional[int],
        reason: str,
    ) -> Optional[StudentReviewRequest]:
        if (participation_id is None) == (evaluation_result_id is None):
            return None
        if participation_id is not None:
            target = self._session.execute(
                select(StudentParticipationORM, CourseORM.id)
                .join(StudentORM, StudentORM.id == StudentParticipationORM.student_id)
                .join(DecisionRunORM, DecisionRunORM.id == StudentParticipationORM.decision_run_id)
                .join(ClassSessionORM, ClassSessionORM.id == DecisionRunORM.class_session_id)
                .join(CourseORM, CourseORM.id == ClassSessionORM.course_id)
                .where(
                    StudentParticipationORM.id == participation_id,
                    StudentORM.user_id == student_user_id,
                    StudentORM.active.is_(True),
                    StudentParticipationORM.grade_visible.is_(True),
                    StudentParticipationORM.voided.is_(False),
                )
            ).first()
            if target is None:
                return None
            course_id = target[1]
        else:
            target = self._session.execute(
                select(StudentEvaluationResultORM, CourseEvaluationORM.course_id)
                .join(
                    CourseEvaluationORM,
                    CourseEvaluationORM.id == StudentEvaluationResultORM.evaluation_id,
                )
                .join(StudentORM, StudentORM.id == StudentEvaluationResultORM.student_id)
                .where(
                    StudentEvaluationResultORM.id == evaluation_result_id,
                    StudentORM.user_id == student_user_id,
                    StudentORM.active.is_(True),
                    StudentEvaluationResultORM.grade_visible.is_(True),
                )
            ).first()
            if target is None:
                return None
            course_id = target[1]
        row = StudentReviewRequestORM(
            participation_id=participation_id,
            evaluation_result_id=evaluation_result_id,
            student_user_id=student_user_id,
            course_id=course_id,
            reason=reason,
            status="pending",
        )
        self._session.add(row)
        self._session.flush()
        return self._to_entity(
            self._session.execute(
                self._request_query().where(StudentReviewRequestORM.id == row.id)
            ).one()
        )

    def list_for_student(self, student_user_id: int) -> List[StudentReviewRequest]:
        rows = self._session.execute(
            self._request_query()
            .where(StudentReviewRequestORM.student_user_id == student_user_id)
            .order_by(
                StudentReviewRequestORM.created_at.desc(),
                StudentReviewRequestORM.id.desc(),
            )
        ).all()
        return [self._to_entity(row) for row in rows]

    def list_by_course(self, course_id: int) -> List[StudentReviewRequest]:
        rows = self._session.execute(
            self._request_query()
            .where(StudentReviewRequestORM.course_id == course_id)
            .order_by(
                StudentReviewRequestORM.created_at.desc(),
                StudentReviewRequestORM.id.desc(),
            )
        ).all()
        return [self._to_entity(row) for row in rows]

    def update_resolution(
        self,
        course_id: int,
        request_id: int,
        status: str,
        resolution_comment: Optional[str],
        revised_score: Optional[float],
    ) -> Optional[StudentReviewRequest]:
        request = self._session.execute(
            select(StudentReviewRequestORM).where(
                StudentReviewRequestORM.course_id == course_id,
                StudentReviewRequestORM.id == request_id,
            )
        ).scalar_one_or_none()
        if request is None:
            return None
        target = (
            self._session.get(StudentParticipationORM, request.participation_id)
            if request.participation_id is not None
            else self._session.get(StudentEvaluationResultORM, request.evaluation_result_id)
        )
        if revised_score is not None and target is not None:
            target.score = revised_score
        request.status = status
        request.resolution_comment = resolution_comment
        request.updated_at = datetime.now(timezone.utc)
        self._session.flush()
        return self._to_entity(
            self._session.execute(
                self._request_query().where(StudentReviewRequestORM.id == request.id)
            ).one()
        )


class SqlAlchemyGroupPlanRepository(GroupPlanRepository):
    def __init__(self, session: Session):
        self._session = session

    @staticmethod
    def _to_plan(row: CourseGroupPlanORM) -> CourseGroupPlan:
        return CourseGroupPlan(
            id=row.id,
            course_id=row.course_id,
            name=row.name,
            max_group_size=row.max_group_size,
            groups=[
                StudentGroup(name=group["name"], student_ids=list(group["student_ids"]))
                for group in row.groups
            ],
            created_at=row.created_at,
        )

    def create(
        self,
        course_id: int,
        name: str,
        max_group_size: int,
        groups: List[StudentGroup],
    ) -> CourseGroupPlan:
        row = CourseGroupPlanORM(
            course_id=course_id,
            name=name,
            max_group_size=max_group_size,
            groups=[{"name": group.name, "student_ids": group.student_ids} for group in groups],
        )
        self._session.add(row)
        self._session.flush()
        return self._to_plan(row)

    def get(self, plan_id: int) -> Optional[CourseGroupPlan]:
        row = self._session.get(CourseGroupPlanORM, plan_id)
        return self._to_plan(row) if row is not None else None

    def list_by_course(self, course_id: int) -> List[CourseGroupPlan]:
        rows = self._session.execute(
            select(CourseGroupPlanORM)
            .where(CourseGroupPlanORM.course_id == course_id)
            .order_by(CourseGroupPlanORM.created_at.desc(), CourseGroupPlanORM.id.desc())
        ).scalars().all()
        return [self._to_plan(row) for row in rows]

    def update(
        self,
        plan_id: int,
        name: str,
        max_group_size: int,
        groups: List[StudentGroup],
    ) -> Optional[CourseGroupPlan]:
        row = self._session.get(CourseGroupPlanORM, plan_id)
        if row is None:
            return None
        row.name = name
        row.max_group_size = max_group_size
        row.groups = [{"name": group.name, "student_ids": group.student_ids} for group in groups]
        self._session.flush()
        return self._to_plan(row)

    def delete(self, plan_id: int) -> bool:
        row = self._session.get(CourseGroupPlanORM, plan_id)
        if row is None:
            return False
        self._session.delete(row)
        return True


class SqlAlchemyGroupExpositionRepository(GroupExpositionRepository):
    def __init__(self, session: Session):
        self._session = session

    def _to_exposition(self, row: GroupExpositionORM) -> GroupExposition:
        member_rows = self._session.execute(
            select(GroupExpositionMemberScoreORM, StudentORM)
            .join(StudentORM, StudentORM.id == GroupExpositionMemberScoreORM.student_id)
            .where(GroupExpositionMemberScoreORM.exposition_id == row.id)
            .order_by(
                # Primero quienes tienen orden de exposición; luego el resto.
                GroupExpositionMemberScoreORM.position.is_(None),
                GroupExpositionMemberScoreORM.position,
                GroupExpositionMemberScoreORM.id,
            )
        ).all()
        return GroupExposition(
            id=row.id,
            course_id=row.course_id,
            group_name=row.group_name,
            group_score=row.group_score,
            created_at=row.created_at,
            updated_at=row.updated_at,
            members=[
                GroupExpositionMemberScore(
                    student_id=member.student_id,
                    external_ref=student.external_ref,
                    display_name=student.display_name,
                    present=member.present,
                    score=member.score,
                    position=member.position,
                    comment=member.comment,
                    final_score=member.final_score,
                )
                for member, student in member_rows
            ],
            class_session_id=row.class_session_id,
            group_plan_id=row.group_plan_id,
            plan_name=row.plan_name,
            comment=row.comment,
            duration_seconds=row.duration_seconds,
            event=row.event,
            selected_id=row.selected_id,
        )

    @staticmethod
    def _member_row(entry: GroupExpositionMemberEntry) -> GroupExpositionMemberScoreORM:
        return GroupExpositionMemberScoreORM(
            student_id=entry.student_id,
            score=entry.score,
            present=entry.present,
            position=entry.position,
            comment=entry.comment,
            final_score=entry.final_score,
        )

    def register_selected(
        self,
        course_id: int,
        group_name: str,
        member_ids: List[int],
        group_plan_id: Optional[int] = None,
        class_session_id: Optional[int] = None,
    ) -> SelectedGroupExposition:
        row = SelectedGroupExpositionORM(
            course_id=course_id,
            group_name=group_name,
            member_ids=[int(student_id) for student_id in member_ids],
            group_plan_id=group_plan_id,
            class_session_id=class_session_id,
        )
        self._session.add(row)
        self._session.flush()
        return SelectedGroupExposition(
            id=row.id,
            course_id=row.course_id,
            group_name=row.group_name,
            member_ids=list(row.member_ids),
            selected_at=row.selected_at,
            group_plan_id=row.group_plan_id,
            class_session_id=row.class_session_id,
        )

    def list_selected(self, course_id: int) -> List[SelectedGroupExposition]:
        rows = self._session.execute(
            select(SelectedGroupExpositionORM)
            .where(
                SelectedGroupExpositionORM.course_id == course_id,
                ~exists().where(
                    GroupExpositionORM.selected_id == SelectedGroupExpositionORM.id
                ),
            )
            .order_by(
                SelectedGroupExpositionORM.selected_at.desc(),
                SelectedGroupExpositionORM.id.desc(),
            )
        ).scalars().all()
        return [
            SelectedGroupExposition(
                id=row.id,
                course_id=row.course_id,
                group_name=row.group_name,
                member_ids=list(row.member_ids),
                selected_at=row.selected_at,
                group_plan_id=row.group_plan_id,
                class_session_id=row.class_session_id,
            )
            for row in rows
        ]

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
        row = GroupExpositionORM(
            course_id=course_id,
            class_session_id=class_session_id,
            group_plan_id=group_plan_id,
            plan_name=plan_name,
            group_name=group_name,
            group_score=group_score,
            comment=comment,
            duration_seconds=duration_seconds,
            event=event,
            selected_id=selected_id,
            member_scores=[self._member_row(entry) for entry in members],
        )
        self._session.add(row)
        self._session.flush()
        return self._to_exposition(row)

    def get(self, exposition_id: int) -> Optional[GroupExposition]:
        row = self._session.get(GroupExpositionORM, exposition_id)
        return self._to_exposition(row) if row is not None else None

    def update(
        self,
        exposition_id: int,
        group_score: float,
        members: List[GroupExpositionMemberEntry],
        comment: Optional[str] = None,
        duration_seconds: Optional[int] = None,
        event: str = "Formulación preliminar del problema",
    ) -> Optional[GroupExposition]:
        row = self._session.get(GroupExpositionORM, exposition_id)
        if row is None:
            return None
        row.group_score = group_score
        row.comment = comment
        row.duration_seconds = duration_seconds
        row.event = event
        row.updated_at = datetime.now(timezone.utc)
        existing = {member.student_id: member for member in row.member_scores}
        submitted_ids = {entry.student_id for entry in members}
        for student_id, member in existing.items():
            if student_id not in submitted_ids:
                row.member_scores.remove(member)  # delete-orphan lo borra
        for entry in members:
            member = existing.get(entry.student_id)
            if member is None:
                row.member_scores.append(self._member_row(entry))
            else:
                member.score = entry.score
                member.present = entry.present
                member.position = entry.position
                member.comment = entry.comment
                member.final_score = entry.final_score
        self._session.flush()
        return self._to_exposition(row)

    def list_by_course(self, course_id: int, limit: int = 200) -> List[GroupExposition]:
        rows = self._session.execute(
            select(GroupExpositionORM)
            .where(GroupExpositionORM.course_id == course_id)
            .order_by(GroupExpositionORM.created_at.desc(), GroupExpositionORM.id.desc())
            .limit(limit)
        ).scalars().all()
        return [self._to_exposition(row) for row in rows]

    def _effective_session_date(self):
        created_at_date = (
            func.date(GroupExpositionORM.created_at)
            if self._session.get_bind().dialect.name == "sqlite"
            else cast(GroupExpositionORM.created_at, Date)
        )
        return func.coalesce(
            ClassSessionORM.session_date,
            created_at_date,
        )

    def weekly_group_score_averages(
        self, course_id: int, start_on: date, end_on: date
    ) -> List[Tuple[int, date, float, int]]:
        effective_date = self._effective_session_date()
        rows = self._session.execute(
            select(
                GroupExpositionMemberScoreORM.student_id,
                effective_date,
                func.avg(GroupExpositionORM.group_score),
                func.count(GroupExpositionORM.id),
            )
            .join(
                GroupExpositionORM,
                GroupExpositionORM.id == GroupExpositionMemberScoreORM.exposition_id,
            )
            .outerjoin(
                ClassSessionORM,
                ClassSessionORM.id == GroupExpositionORM.class_session_id,
            )
            .where(
                GroupExpositionORM.course_id == course_id,
                effective_date >= start_on,
                effective_date <= end_on,
            )
            .group_by(GroupExpositionMemberScoreORM.student_id, effective_date)
        ).all()
        return [
            (student_id, session_date, float(average), int(count))
            for student_id, session_date, average, count in rows
        ]

    def weekly_group_details(
        self, course_id: int, student_id: int, start_on: date, end_on: date
    ) -> List[Tuple[int, str, float, Optional[str], date, datetime, bool, Optional[float]]]:
        effective_date = self._effective_session_date()
        rows = self._session.execute(
            select(GroupExpositionORM, GroupExpositionMemberScoreORM, effective_date)
            .join(
                GroupExpositionMemberScoreORM,
                GroupExpositionMemberScoreORM.exposition_id == GroupExpositionORM.id,
            )
            .outerjoin(
                ClassSessionORM,
                ClassSessionORM.id == GroupExpositionORM.class_session_id,
            )
            .where(
                GroupExpositionORM.course_id == course_id,
                GroupExpositionMemberScoreORM.student_id == student_id,
                effective_date >= start_on,
                effective_date <= end_on,
            )
            .order_by(effective_date, GroupExpositionORM.created_at, GroupExpositionORM.id)
        ).all()
        return [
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
            for exposition, member, session_date in rows
        ]

    def detach_plan(self, plan_id: int) -> None:
        self._session.execute(
            update(GroupExpositionORM)
            .where(GroupExpositionORM.group_plan_id == plan_id)
            .values(group_plan_id=None)
        )

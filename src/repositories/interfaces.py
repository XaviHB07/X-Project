"""Contratos abstractos de persistencia (patrón Repository) y de
transacción (patrón Unit of Work).

Nada en este archivo sabe qué motor de base de datos hay detrás. Eso es
intencional: `src/services/selection_service.py` importa SOLO de aquí,
nunca de `repositories/sqlalchemy` ni de `repositories/in_memory`
directamente. Quien decide qué implementación concreta usar es la
"composition root" del programa (`src/services/bootstrap.py`), típicamente
en función de una variable de entorno o de si estamos corriendo tests.

Esto es lo que en el texto del asesor se resume como "Base de datos como
fuente de verdad" + "actualización atómica dentro de una transacción":
aquí es donde se modela ese contrato, sin comprometerse todavía a una
tecnología concreta.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Dict, List, Optional, Sequence, Tuple

from src.domain.entities import (
    AttendanceRecord,
    AcademicCycle,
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
    EvaluationStudentRecord,
    Student,
    StudentAccount,
    StudentEvaluationHistory,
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


class DuplicateStudentError(ValueError):
    """Se intentó dejar a dos estudiantes del mismo curso con el mismo
    `external_ref`."""


class DuplicateAcademicCycleError(ValueError):
    """Ya existe un ciclo académico con ese nombre."""


class AcademicCycleInUseError(ValueError):
    """El ciclo tiene cursos asociados y no puede eliminarse (HU-C3)."""


class DuplicateCourseCodeError(ValueError):
    """Ya existe un curso con ese código dentro del mismo ciclo (HU-C4)."""


class CourseInUseError(ValueError):
    """El curso tiene datos asociados y no puede eliminarse (HU-C4)."""


class ParticipationDecisionNotFoundError(ValueError):
    """La decisión no existe o no pertenece al curso indicado."""


class InvalidParticipationStudentError(ValueError):
    """El estudiante no fue seleccionado en la decisión indicada."""


class CourseRepository(ABC):
    """Persistencia de cursos (el contenedor de estudiantes)."""

    @abstractmethod
    def create(
        self, name: str, cycle_id: Optional[int] = None, code: Optional[str] = None
    ) -> Course:
        """Lanza `DuplicateCourseCodeError` si el código ya existe en el ciclo."""
        ...

    @abstractmethod
    def get(self, course_id: int) -> Optional[Course]: ...

    @abstractmethod
    def update(
        self,
        course_id: int,
        *,
        name: Optional[str] = None,
        code: Optional[str] = None,
        enabled: Optional[bool] = None,
        clear_code: bool = False,
    ) -> Optional[Course]:
        """HU-C4: modifica solo los campos indicados. Devuelve `None` si el
        curso no existe; lanza `DuplicateCourseCodeError` si el código ya lo
        usa otro curso del mismo ciclo."""
        ...

    @abstractmethod
    def count_associated_data(self, course_id: int) -> int:
        """Cantidad de registros que dependen del curso (matrículas,
        sesiones, materiales, evaluaciones, grupos, actividades...)."""
        ...

    @abstractmethod
    def delete(self, course_id: int) -> bool:
        """HU-C4: elimina el curso solo si no tiene datos asociados (lanza
        `CourseInUseError`); devuelve `False` si no existe."""
        ...

    @abstractmethod
    def list_all(self) -> List[Course]:
        """Todos los cursos, del más antiguo al más reciente (HU-S1: el
        docente elige el curso sobre el que inicia la sesión)."""
        ...

    @abstractmethod
    def claim_roster_import(self, course_id: int) -> bool:
        """Atomically claims the course's one roster import for its cycle."""
        ...


class ExposureTimeSettingsRepository(ABC):
    """Persistencia de límites de tiempo de exposición por curso."""

    @abstractmethod
    def get_or_create(self, course_id: int) -> ExposureTimeSettings: ...

    @abstractmethod
    def update(
        self,
        course_id: int,
        min_minutes: int,
        max_minutes: int,
        min_score: float,
        max_score: float,
    ) -> ExposureTimeSettings: ...


class CourseMaterialRepository(ABC):
    """Persistencia de documentos académicos y su texto extraído."""

    @abstractmethod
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
    ) -> CourseMaterial: ...

    @abstractmethod
    def get(self, course_id: int, material_id: int) -> Optional[CourseMaterial]: ...

    @abstractmethod
    def get_content(
        self, course_id: int, material_id: int
    ) -> Optional[CourseMaterialContent]: ...

    @abstractmethod
    def list_by_course(self, course_id: int) -> List[CourseMaterial]: ...

    @abstractmethod
    def replace_file(
        self,
        course_id: int,
        material_id: int,
        file_name: str,
        content_type: str,
        size_bytes: int,
        file_data: bytes,
        extracted_text: str,
    ) -> Optional[CourseMaterial]: ...

    @abstractmethod
    def delete(self, course_id: int, material_id: int) -> bool: ...


class AcademicCycleRepository(ABC):
    """Persistencia de ciclos académicos que agrupan cursos.

    El nombre es único por dueño: dos docentes pueden tener cada uno su
    ciclo "2026-II", pero un mismo docente no puede repetirlo. Los ciclos
    sin dueño (creados por el Administrador) comparten un solo espacio de
    nombres.
    """

    @abstractmethod
    def create(
        self,
        name: str,
        starts_on: Optional[date] = None,
        ends_on: Optional[date] = None,
        owner_teacher_id: Optional[int] = None,
        specialty_id: Optional[int] = None,
    ) -> AcademicCycle: ...

    @abstractmethod
    def get(self, cycle_id: int) -> Optional[AcademicCycle]: ...

    @abstractmethod
    def list_all(self) -> List[AcademicCycle]: ...

    @abstractmethod
    def set_starts_on(self, cycle_id: int, starts_on: date) -> Optional[AcademicCycle]: ...

    @abstractmethod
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
        """Modifica solo los campos indicados (HU-C3). Devuelve `None` si el
        ciclo no existe; lanza `DuplicateAcademicCycleError` si el nuevo
        nombre ya lo usa otro ciclo del mismo dueño."""
        ...

    @abstractmethod
    def count_courses(self, cycle_id: int) -> int: ...

    @abstractmethod
    def delete(self, cycle_id: int) -> bool:
        """Elimina definitivamente el ciclo. Lanza `AcademicCycleInUseError`
        si tiene cursos asociados; devuelve `False` si no existe."""
        ...


class StudentAccountRepository(ABC):
    @abstractmethod
    def get_by_email(self, email: str) -> Optional[StudentAccount]: ...

    @abstractmethod
    def get_by_username(self, username: str) -> Optional[StudentAccount]: ...

    @abstractmethod
    def update_username(self, account_id: int, username: str) -> StudentAccount: ...

    @abstractmethod
    def create_student(
        self,
        username: str,
        full_name: str,
        email: Optional[str],
        password_hash: str,
        temp_password_expires_at: Optional[datetime] = None,
    ) -> StudentAccount: ...

    @abstractmethod
    def has_enrollments_outside_course(self, account_id: int, course_id: int) -> bool:
        """H-005: ¿la cuenta tiene matrículas en cursos distintos de `course_id`?"""


class StudentRepository(ABC):
    """Persistencia de la IDENTIDAD del estudiante (datos que casi no
    cambian). El estado bayesiano mutable vive aparte, en
    `StudentStateRepository` — ver el docstring de `domain/entities.py`
    para la justificación de esta separación.
    """

    @abstractmethod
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
        """Devuelve el estudiante si ya existe (por `external_ref` dentro
        del curso); si no, lo crea junto con su `StudentState` inicial
        en `Beta(alpha_init, beta_init)`. Es idempotente a propósito: un
        cliente puede llamarlo en cada request de "matrícula" sin
        preocuparse por duplicados.
        """
        ...

    @abstractmethod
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
        """Crea o actualiza un estudiante a partir de una fila del Excel
        (HU-C1). A diferencia de `get_or_create`, si el estudiante ya
        existe SÍ actualiza su nombre (y lo reactiva si estaba retirado).

        Devuelve `(estudiante, estado)` con estado `"created"`,
        `"updated"` o `"unchanged"`, para que quien importa pueda
        informar al docente qué pasó con cada fila.
        """
        ...

    @abstractmethod
    def update(
        self,
        student_id: int,
        external_ref: Optional[str] = None,
        display_name: Optional[str] = None,
        active: Optional[bool] = None,
        phone_number: Optional[str] = None,
        email: Optional[str] = None,
    ) -> Optional[Student]:
        """Actualiza los campos no-`None`. Devuelve `None` si el
        estudiante no existe; lanza `DuplicateStudentError` si el nuevo
        `external_ref` ya lo usa otro estudiante del mismo curso."""
        ...

    @abstractmethod
    def get(self, student_id: int) -> Optional[Student]: ...

    @abstractmethod
    def list_by_course(self, course_id: int, include_inactive: bool = False) -> List[Student]: ...


class StudentStateRepository(ABC):
    """Persistencia del estado bayesiano (alpha, beta, n_present, n_selected).

    Esta es la interfaz donde se juega la concurrencia. Ver la
    implementación en `repositories/sqlalchemy/repository_impl.py` para
    el detalle de cómo se evita el "lost update" quDe describía el
    asesor cuando dos requests intentan actualizar al mismo estudiante
    casi al mismo tiempo.
    """

    @abstractmethod
    def get_candidates_for_update(self, student_ids: Sequence[int]) -> List[Candidate]:
        """Lee el estado actual de los estudiantes dados, tomando un
        bloqueo de escritura sobre esas filas (equivalente a
        `SELECT ... FOR UPDATE`) que se mantiene hasta que la unidad de
        trabajo actual haga `commit()` o `rollback()`.

        Debe llamarse siempre DENTRO de una `UnitOfWork` activa: es la
        forma de garantizar que, entre el momento en que se lee alpha/beta
        y el momento en que se escribe el nuevo valor, ninguna otra
        transacción concurrente pueda leer o modificar esas mismas filas.
        """
        ...

    @abstractmethod
    def get_candidates_readonly(self, student_ids: Sequence[int]) -> List[Candidate]:
        """Igual que `get_candidates_for_update`, pero SIN bloquear filas.

        Se usa para lecturas que no van a derivar en una escritura (p.
        ej. mostrar el estado actual de un estudiante en un endpoint
        `GET`, o calcular métricas de equidad). Bloquear filas para una
        simple lectura sería innecesariamente costoso y podría generar
        contención con las transacciones de escritura reales.
        """
        ...

    @abstractmethod
    def get_all_candidates_for_course(self, course_id: int) -> List[Candidate]:
        """Estado actual de TODOS los estudiantes de un curso, sin
        bloqueo. Lo usa `FairnessMetricsService` para calcular Gini/CV/
        cobertura sobre el curso completo.
        """
        ...

    @abstractmethod
    def apply_updates(
        self,
        generic_updates: List[GenericCountersUpdate],
        posterior_updates: List[PosteriorUpdate],
    ) -> None:
        """Aplica los deltas calculados por la estrategia como
        incrementos atómicos (`columna = columna + delta`) directamente
        en el motor de persistencia, en vez de leer-modificar-escribir en
        Python. Esa diferencia es la que evita perder actualizaciones
        bajo concurrencia (ver la implementación SQLAlchemy para el
        detalle exacto del SQL generado).
        """
        ...


class ClassSessionRepository(ABC):
    """Persistencia de sesiones de clase (una ocurrencia concreta de
    "clase" o "evento de selección" dentro de un curso).
    """

    @abstractmethod
    def create(
        self,
        course_id: int,
        label: Optional[str] = None,
        session_date: Optional[date] = None,
        topic: Optional[str] = None,
    ) -> ClassSession:
        """Si `session_date` es `None` se usa la fecha actual (UTC)."""
        ...

    @abstractmethod
    def get(self, class_session_id: int) -> Optional[ClassSession]: ...

    @abstractmethod
    def list_by_course(self, course_id: int) -> List[ClassSession]:
        """Sesiones del curso, la más reciente primero."""
        ...


class SyllabusRepository(ABC):
    """Persistencia de la planificación (sílabo) del curso: qué tema
    corresponde a cada fecha. Alimenta la propuesta de tema de HU-S1."""

    @abstractmethod
    def upsert(self, course_id: int, session_date: date, topic: str) -> SyllabusEntry:
        """Una sola entrada por (curso, fecha): si ya existía, reemplaza el tema."""
        ...

    @abstractmethod
    def get_topic_for_date(self, course_id: int, session_date: date) -> Optional[str]: ...

    @abstractmethod
    def list_by_course(self, course_id: int) -> List[SyllabusEntry]: ...


class AttendanceRepository(ABC):
    """Asistencia por sesión (HU-S2)."""

    @abstractmethod
    def set_many(self, class_session_id: int, present_by_student: Dict[int, bool]) -> None:
        """Crea o actualiza la marca de asistencia de cada estudiante dado."""
        ...

    @abstractmethod
    def list_for_session(self, class_session_id: int) -> List[AttendanceRecord]: ...

    @abstractmethod
    def present_ids(self, class_session_id: int) -> List[int]:
        """Ids de los estudiantes marcados como presentes. Un estudiante
        sin registro de asistencia NO cuenta como presente."""
        ...


class DecisionRunRepository(ABC):
    """Persistencia de cada invocación del servicio de selección — la
    unidad transaccional central del sistema (ver docstring de
    `domain/entities.DecisionRun`).
    """

    @abstractmethod
    def create(
        self,
        class_session_id: int,
        method_name: str,
        k_requested: int,
        k_selected: int,
        request_id: Optional[str],
    ) -> DecisionRun: ...

    @abstractmethod
    def get(self, decision_run_id: int) -> Optional[DecisionRun]: ...

    def find_by_request(self, class_session_id: int, request_id: str):
        """REN-06 (H-033): decisión ya registrada con esa clave en la sesión,
        como `(DecisionRun, ids considerados, ids seleccionados)`, o `None`."""
        return None


class EventRepository(ABC):
    """Log de eventos de selección: la traza de auditoría detallada que
    complementa al estado resumido (`StudentState`). Ver la discusión
    del asesor sobre "estado actual" vs "historial de eventos".
    """

    @abstractmethod
    def log_decision(
        self,
        decision_run_id: int,
        considered_before: Dict[int, Candidate],
        selected_ids: List[int],
        posterior_updates: Dict[int, PosteriorUpdate],
    ) -> None:
        """Registra un evento por cada candidato considerado (presente),
        con su estado ANTES y DESPUÉS de esta decisión, para poder
        reconstruir/explicar cualquier decisión pasada sin tener que
        recalcular nada a partir del estado actual.
        """
        ...

    @abstractmethod
    def history_for_student(
        self, student_id: int, limit: int = 100
    ) -> List[SelectionEventRecord]:
        """Historial de eventos de un estudiante, más reciente primero."""
        ...


class ParticipationRepository(ABC):
    """Calificaciones y asistencia de estudiantes seleccionados."""

    @abstractmethod
    def record_many(
        self,
        course_id: int,
        decision_run_id: int,
        score_and_presence_by_student: Dict[int, Tuple[float, bool]],
        details_by_student: Optional[
            Dict[int, Tuple[Optional[str], Optional[str], int, bool]]
        ] = None,
    ) -> List[StudentParticipation]:
        """Guarda o actualiza la participación de estudiantes de una decisión.

        `details_by_student` mapea student_id -> (pregunta, comentario,
        dificultad, visibilidad de nota).
        """
        ...

    @abstractmethod
    def list_by_course(self, course_id: int, limit: int = 200) -> List[StudentParticipation]:
        """Historial más reciente primero."""
        ...

    @abstractmethod
    def set_grade_visibility(
        self, course_id: int, participation_id: int, visible: bool
    ) -> Optional[StudentParticipation]:
        """Cambia la visibilidad de una nota solo si pertenece al curso."""
        ...

    @abstractmethod
    def set_comment(
        self, course_id: int, participation_id: int, comment: Optional[str]
    ) -> Optional[StudentParticipation]:
        """Edita el comentario de una participación del curso."""
        ...

    @abstractmethod
    def set_voided(
        self, course_id: int, participation_id: int, voided: bool
    ) -> Optional[StudentParticipation]:
        """Anula o restaura una participación dentro del curso indicado."""
        ...

    @abstractmethod
    def weekly_score_averages(
        self, course_id: int, start_on: date, end_on: date
    ) -> List[Tuple[int, date, float, int]]:
        """Promedios agrupados por estudiante y fecha de sesión."""
        ...

    @abstractmethod
    def weekly_details(
        self, course_id: int, student_id: int, start_on: date, end_on: date
    ) -> List[Tuple[StudentParticipation, date, datetime]]:
        """Participaciones individuales de un estudiante en una semana.

        La fecha corresponde a la sesión y la fecha-hora al momento de la
        selección registrada en la decisión.
        """
        ...


class StudentReviewRequestRepository(ABC):
    def has_open_request(
        self, student_user_id: int, participation_id: Optional[int], evaluation_result_id: Optional[int]
    ) -> bool:
        """H-028: ¿ya hay una solicitud pendiente o en revisión para esa nota?"""
        return False

    @abstractmethod
    def create_for_visible_target(
        self,
        student_user_id: int,
        participation_id: Optional[int],
        evaluation_result_id: Optional[int],
        reason: str,
    ) -> Optional[StudentReviewRequest]:
        """Crea una solicitud para un resultado propio, activo y publicado."""
        ...

    @abstractmethod
    def list_for_student(self, student_user_id: int) -> List[StudentReviewRequest]:
        ...

    @abstractmethod
    def list_by_course(self, course_id: int) -> List[StudentReviewRequest]:
        ...

    @abstractmethod
    def update_resolution(
        self,
        course_id: int,
        request_id: int,
        status: str,
        resolution_comment: Optional[str],
        revised_score: Optional[float],
    ) -> Optional[StudentReviewRequest]:
        ...


class CourseEvaluationRepository(ABC):
    @abstractmethod
    def create(self, course_id: int, title: str) -> CourseEvaluation: ...

    @abstractmethod
    def list_by_course(self, course_id: int) -> List[CourseEvaluation]: ...

    @abstractmethod
    def list_students(
        self, course_id: int, evaluation_id: int
    ) -> Optional[List[EvaluationStudentRecord]]:
        """Devuelve la lista activa del curso con el resultado guardado, si existe."""
        ...

    @abstractmethod
    def save_student_result(
        self,
        course_id: int,
        evaluation_id: int,
        student_id: int,
        score: Optional[float],
        feedback: Optional[str],
        grade_visible: bool,
    ) -> Optional[EvaluationStudentRecord]:
        ...

    @abstractmethod
    def list_for_student(self, student_user_id: int) -> List[StudentEvaluationHistory]:
        """Evaluaciones publicadas para el portal del estudiante."""
        ...


class GroupPlanRepository(ABC):
    """Propuestas guardadas de distribución de estudiantes en grupos."""

    @abstractmethod
    def create(
        self,
        course_id: int,
        name: str,
        max_group_size: int,
        groups: List[StudentGroup],
    ) -> CourseGroupPlan: ...

    @abstractmethod
    def get(self, plan_id: int) -> Optional[CourseGroupPlan]: ...

    @abstractmethod
    def list_by_course(self, course_id: int) -> List[CourseGroupPlan]: ...

    @abstractmethod
    def update(
        self,
        plan_id: int,
        name: str,
        max_group_size: int,
        groups: List[StudentGroup],
    ) -> Optional[CourseGroupPlan]: ...

    @abstractmethod
    def delete(self, plan_id: int) -> bool: ...


class GroupExpositionRepository(ABC):
    """Notas de exposiciones grupales (nota grupal + nota por integrante)."""

    @abstractmethod
    def register_selected(
        self,
        course_id: int,
        group_name: str,
        member_ids: List[int],
        group_plan_id: Optional[int] = None,
        class_session_id: Optional[int] = None,
    ) -> SelectedGroupExposition: ...

    @abstractmethod
    def list_selected(self, course_id: int) -> List[SelectedGroupExposition]: ...

    @abstractmethod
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
    ) -> GroupExposition: ...

    @abstractmethod
    def get(self, exposition_id: int) -> Optional[GroupExposition]: ...

    @abstractmethod
    def update(
        self,
        exposition_id: int,
        group_score: float,
        members: List[GroupExpositionMemberEntry],
        comment: Optional[str] = None,
        duration_seconds: Optional[int] = None,
        event: str = "Formulación preliminar del problema",
    ) -> Optional[GroupExposition]:
        """Reemplaza la nota grupal y las notas individuales. Devuelve
        `None` si la exposición no existe."""
        ...

    @abstractmethod
    def list_by_course(self, course_id: int, limit: int = 200) -> List[GroupExposition]:
        """Exposiciones calificadas del curso, la más reciente primero."""
        ...

    @abstractmethod
    def weekly_group_score_averages(
        self, course_id: int, start_on: date, end_on: date
    ) -> List[Tuple[int, date, float, int]]:
        """Promedios de nota grupal por integrante y fecha efectiva."""
        ...

    @abstractmethod
    def weekly_group_details(
        self, course_id: int, student_id: int, start_on: date, end_on: date
    ) -> List[Tuple[int, str, float, Optional[str], date, datetime, bool, Optional[float]]]:
        """Notas grupales y datos de cada exposición del integrante."""
        ...

    @abstractmethod
    def detach_plan(self, plan_id: int) -> None:
        """Quita la referencia a una propuesta que se va a eliminar (las
        notas se conservan con el nombre copiado de la propuesta)."""
        ...


class UnitOfWork(ABC):
    """Agrupa todos los repositorios de una transacción y garantiza que
    se confirman o se descartan juntos (patrón Unit of Work).

    Uso esperado (ver `services/selection_service.py`):

        with uow_factory() as uow:
            candidates = uow.student_states.get_candidates_for_update(ids)
            ...
            uow.student_states.apply_updates(...)
            uow.events.log_decision(...)
            uow.commit()

    Si `commit()` nunca se llama (p. ej. porque una excepción interrumpe
    el bloque `with`), `__exit__` hace `rollback()` automáticamente: o se
    guarda todo el resultado de la decisión, o no se guarda nada.
    """

    courses: CourseRepository
    course_materials: CourseMaterialRepository
    exposure_time_settings: ExposureTimeSettingsRepository
    cycles: AcademicCycleRepository
    students: StudentRepository
    student_states: StudentStateRepository
    class_sessions: ClassSessionRepository
    syllabus: SyllabusRepository
    attendance: AttendanceRepository
    decision_runs: DecisionRunRepository
    events: EventRepository
    participations: ParticipationRepository
    evaluations: CourseEvaluationRepository
    review_requests: StudentReviewRequestRepository
    group_plans: GroupPlanRepository
    group_expositions: GroupExpositionRepository
    student_accounts: StudentAccountRepository

    @abstractmethod
    def __enter__(self) -> "UnitOfWork": ...

    @abstractmethod
    def __exit__(self, exc_type, exc_val, exc_tb) -> None: ...

    @abstractmethod
    def commit(self) -> None: ...

    @abstractmethod
    def rollback(self) -> None: ...

"""Esquemas Pydantic de request/response.

Se mantienen separados de `src/domain/entities.py` y
`src/domain/value_objects.py` a propósito: el dominio no debería
depender de Pydantic (podría usarse sin FastAPI, p. ej. desde
`scripts/run_experiment.py`), y el esquema HTTP puede necesitar
validaciones o formas distintas a las del dominio interno (paginación,
campos opcionales para el cliente, etc.) sin que eso contamine el
dominio.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


def _clean_course_code(value: Optional[str]) -> Optional[str]:
    """HU-C4: el código se guarda en mayúsculas y sin espacios."""
    if value is None:
        return None
    cleaned = "".join(value.split()).upper()
    return cleaned or None


class CourseCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, examples=["Cálculo II - Sección 4"])
    cycle_id: Optional[int] = Field(None, gt=0)
    # HU-C4: código del curso (p. ej. "SI807U"). Opcional en la API para no
    # romper clientes anteriores; la interfaz lo pide siempre.
    code: Optional[str] = Field(None, max_length=32, examples=["SI807U"])

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("El nombre del curso no puede estar vacío.")
        return cleaned

    @field_validator("code")
    @classmethod
    def _normalize_code(cls, value: Optional[str]) -> Optional[str]:
        return _clean_course_code(value)


class CourseUpdateRequest(BaseModel):
    """HU-C4: modificación parcial del curso (código, nombre, estado).
    Enviar `code: null` borra el código."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    code: Optional[str] = Field(None, max_length=32)
    enabled: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("El nombre del curso no puede estar vacío.")
        return cleaned

    @field_validator("code")
    @classmethod
    def _normalize_code(cls, value: Optional[str]) -> Optional[str]:
        return _clean_course_code(value)


class CourseResponse(BaseModel):
    id: int
    name: str
    created_at: datetime
    cycle_id: Optional[int] = None
    roster_imported: bool = False
    code: Optional[str] = None
    enabled: bool = True


class CourseMaterialResponse(BaseModel):
    id: int
    course_id: int
    class_session_id: Optional[int] = None
    file_name: str
    title: str
    topic: Optional[str] = None
    content_type: str
    size_bytes: int
    created_at: datetime
    updated_at: datetime


class ExposureTimeSettingsRequest(BaseModel):
    min_minutes: int = Field(..., ge=1, le=240)
    max_minutes: int = Field(..., ge=1, le=240)
    min_score: float = Field(0, ge=0, le=1000)
    max_score: float = Field(5, ge=-1000, le=1000)

    @model_validator(mode="after")
    def validate_range(self) -> "ExposureTimeSettingsRequest":
        if self.min_minutes > self.max_minutes:
            raise ValueError("El tiempo mínimo no puede superar al tiempo máximo.")
        if self.min_score >= self.max_score:
            raise ValueError("La nota mínima debe ser menor que la nota máxima.")
        return self


class ExposureTimeSettingsResponse(BaseModel):
    course_id: int
    min_minutes: int
    max_minutes: int
    min_score: float
    max_score: float
    updated_at: datetime


def _clean_cycle_name(value: Optional[str]) -> Optional[str]:
    if value is None:
        return value
    value = value.strip()
    if not value:
        raise ValueError("El nombre del ciclo no puede estar vacío.")
    return value


class AcademicCycleCreateRequest(BaseModel):
    """HU-C3: datos del ciclo académico que registra el docente."""

    name: str = Field(..., min_length=1, max_length=255, examples=["2026-II"])
    starts_on: Optional[date] = None
    ends_on: Optional[date] = None
    # HU-C2: especialidad elegida en la selección encadenada
    # universidad → facultad → especialidad.
    specialty_id: Optional[int] = Field(None, gt=0)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        return _clean_cycle_name(value)

    @model_validator(mode="after")
    def _check_range(self) -> "AcademicCycleCreateRequest":
        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            raise ValueError("La fecha de fin no puede ser anterior a la fecha de inicio.")
        return self


class AcademicCycleResponse(BaseModel):
    id: int
    name: str
    created_at: datetime
    starts_on: Optional[date] = None
    ends_on: Optional[date] = None
    enabled: bool = True
    owner_teacher_id: Optional[int] = None
    # Cursos asociados: el ciclo solo puede eliminarse si es 0 (HU-C3).
    course_count: int = 0
    # Si el usuario actual puede modificar/eliminar el ciclo (dueño o admin).
    can_manage: bool = False
    # HU-C2: contexto institucional del ciclo.
    specialty_id: Optional[int] = None
    faculty_id: Optional[int] = None
    university_id: Optional[int] = None
    specialty_name: Optional[str] = None
    faculty_name: Optional[str] = None
    university_name: Optional[str] = None


class AcademicCycleStartDateRequest(BaseModel):
    starts_on: date


class AcademicCycleUpdateRequest(BaseModel):
    """Modificación parcial del ciclo (HU-C3): solo se cambian los campos
    enviados. Enviar `ends_on: null` borra la fecha de fin. Sigue aceptando
    el cuerpo anterior `{"starts_on": ...}`."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    starts_on: Optional[date] = None
    ends_on: Optional[date] = None
    enabled: Optional[bool] = None
    specialty_id: Optional[int] = Field(default=None, gt=0)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: Optional[str]) -> Optional[str]:
        return _clean_cycle_name(value)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=1024)


class PasswordChangeRequest(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=1024)
    # SEG-06: obligatoria salvo en el cambio forzado del primer ingreso.
    current_password: Optional[str] = Field(None, min_length=1, max_length=1024)


class AuthenticatedUserResponse(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    must_change_password: bool = False


class TeacherAssignmentResponse(AuthenticatedUserResponse):
    last_names: Optional[str] = None
    first_names: Optional[str] = None
    dni: Optional[str] = None
    phone_number: Optional[str] = None
    email: Optional[str] = None
    active: bool = True
    course_ids: List[int]


class TeacherCreatedResponse(TeacherAssignmentResponse):
    temporary_password: str


class TemporaryPasswordResponse(BaseModel):
    temporary_password: str


class TeacherCreateRequest(BaseModel):
    """HU-A8: DNI, apellidos, nombres y estado del docente. HU-A4: si no se
    indica `username`, el usuario es el DNI. `full_name` se acepta para
    clientes anteriores que no separan apellidos y nombres."""

    username: Optional[str] = Field(None, max_length=120)
    last_names: Optional[str] = Field(None, max_length=255)
    first_names: Optional[str] = Field(None, max_length=255)
    full_name: Optional[str] = Field(None, max_length=255)
    dni: str = Field(..., min_length=1, max_length=32)
    phone_number: Optional[str] = Field(None, max_length=32)
    email: str = Field(..., min_length=3, max_length=255)
    # Desde HU-C4 el docente registra sus propios cursos: asignar cursos al
    # crear la cuenta es opcional.
    course_ids: List[int] = Field(default_factory=list)

    @field_validator("username", "last_names", "first_names", "full_name")
    @classmethod
    def _strip_optional_values(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None

    @field_validator("email", "dni")
    @classmethod
    def _strip_required_values(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Este campo no puede estar vacío.")
        return cleaned

    @field_validator("dni")
    @classmethod
    def _normalize_dni(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("email")
    @classmethod
    def _validate_email_shape(cls, value: str) -> str:
        if (
            any(character.isspace() for character in value)
            or value.count("@") != 1
            or "." not in value.rsplit("@", 1)[1]
        ):
            raise ValueError("Ingresa un correo electrónico válido.")
        return value

    @model_validator(mode="after")
    def _require_names(self) -> "TeacherCreateRequest":
        if bool(self.last_names) != bool(self.first_names):
            raise ValueError("Ingresa apellidos y nombres del docente.")
        if not self.last_names and not self.full_name:
            raise ValueError("Ingresa apellidos y nombres del docente.")
        return self


class TeacherUpdateRequest(BaseModel):
    """HU-A8: DNI, apellidos, nombres y estado del docente. HU-A4: si no se
    indica `username`, el usuario es el DNI. `full_name` se acepta para
    clientes anteriores que no separan apellidos y nombres."""

    username: Optional[str] = Field(None, max_length=120)
    last_names: Optional[str] = Field(None, max_length=255)
    first_names: Optional[str] = Field(None, max_length=255)
    full_name: Optional[str] = Field(None, max_length=255)
    dni: str = Field(..., min_length=1, max_length=32)
    phone_number: Optional[str] = Field(None, max_length=32)
    email: str = Field(..., min_length=3, max_length=255)

    @field_validator("username", "last_names", "first_names", "full_name")
    @classmethod
    def _strip_optional_values(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None

    @field_validator("email", "dni")
    @classmethod
    def _strip_required_values(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Este campo no puede estar vacío.")
        return cleaned

    @field_validator("dni")
    @classmethod
    def _normalize_dni(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("email")
    @classmethod
    def _validate_email_shape(cls, value: str) -> str:
        if (
            any(character.isspace() for character in value)
            or value.count("@") != 1
            or "." not in value.rsplit("@", 1)[1]
        ):
            raise ValueError("Ingresa un correo electrónico válido.")
        return value

    @model_validator(mode="after")
    def _require_names(self) -> "TeacherUpdateRequest":
        if bool(self.last_names) != bool(self.first_names):
            raise ValueError("Ingresa apellidos y nombres del docente.")
        if not self.last_names and not self.full_name:
            raise ValueError("Ingresa apellidos y nombres del docente.")
        return self


class TeacherActiveRequest(BaseModel):
    active: bool


class StudentAccountCreateRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=120)
    full_name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=3, max_length=255)

    @field_validator("full_name", "email")
    @classmethod
    def _strip_required_values(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Este campo no puede estar vacío.")
        return cleaned

    @field_validator("email")
    @classmethod
    def _validate_email_shape(cls, value: str) -> str:
        if (
            any(character.isspace() for character in value)
            or value.count("@") != 1
            or "." not in value.rsplit("@", 1)[1]
        ):
            raise ValueError("Ingresa un correo electrónico válido.")
        return value.lower()


    @field_validator("username")
    @classmethod
    def _strip_username(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El código del estudiante no puede estar vacío.")
        return cleaned

class StudentAccountResponse(BaseModel):
    id: int
    username: str
    full_name: str
    email: Optional[str] = None
    role: str = "estudiante"
    course_ids: List[int] = Field(default_factory=list)


class StudentAccountCreatedResponse(StudentAccountResponse):
    temporary_password: str


class TeacherCourseAssignmentRequest(BaseModel):
    course_ids: List[int]

    @field_validator("course_ids")
    @classmethod
    def _unique_course_ids(cls, value: List[int]) -> List[int]:
        if len(value) != len(set(value)) or any(course_id <= 0 for course_id in value):
            raise ValueError("Los cursos deben ser IDs positivos y no repetidos.")
        return value


class StudentEnrollRequest(BaseModel):
    external_ref: str = Field(
        ..., min_length=1, max_length=120,
        description="Identificador estable del estudiante (código de matrícula, DNI, etc.)",
        examples=["2024-0001"],
    )
    display_name: str = Field(..., min_length=1, max_length=255, examples=["Ana Torres"])
    phone_number: Optional[str] = Field(None, max_length=32)
    email: Optional[str] = Field(None, max_length=255)
    alpha_init: float = Field(1.0, gt=0, description="Prior alpha si el estudiante es nuevo.")
    beta_init: float = Field(1.0, gt=0, description="Prior beta si el estudiante es nuevo.")

    @field_validator("external_ref", "display_name")
    @classmethod
    def _strip_required_values(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El código y nombre del estudiante son obligatorios.")
        return cleaned


class StudentResponse(BaseModel):
    id: int
    course_id: int
    external_ref: str
    display_name: str
    phone_number: Optional[str] = None
    email: Optional[str] = None
    user_id: Optional[int] = None
    roster_number: Optional[str] = None
    specialty: Optional[str] = None
    student_condition: Optional[str] = None
    times_repeated: Optional[str] = None
    created_at: datetime
    active: bool = True


class StudentEnrollmentResponse(StudentResponse):
    account_username: str
    temporary_password: Optional[str] = None


class StudentUpdateRequest(BaseModel):
    """Edición parcial: solo se cambian los campos enviados."""

    display_name: Optional[str] = Field(None, min_length=1, max_length=255)
    external_ref: Optional[str] = Field(None, min_length=1, max_length=255)
    phone_number: Optional[str] = Field(None, max_length=32)
    email: Optional[str] = Field(None, max_length=255)
    active: Optional[bool] = Field(
        None, description="false = retirar del curso (conserva su historial); true = reincorporar."
    )

    @model_validator(mode="after")
    def _at_least_one_field(self) -> "StudentUpdateRequest":
        if not self.model_fields_set.intersection(
            {"display_name", "external_ref", "active", "phone_number", "email"}
        ):
            raise ValueError(
                "Envía al menos un campo: display_name, external_ref, active, phone_number o email."
            )
        return self


class RosterRowErrorResponse(BaseModel):
    row: int = Field(..., description="Número de fila en el Excel (la 1 es el encabezado).")
    message: str


class ImportedStudentAccountResponse(BaseModel):
    row_number: int
    username: str
    full_name: str
    email: Optional[str] = None
    temporary_password: str


class UpdatedStudentAccountResponse(BaseModel):
    row_number: int
    username: str
    full_name: str
    email: Optional[str] = None


class RosterImportResponse(BaseModel):
    total_rows: int
    created: int
    updated: int
    unchanged: int
    errors: List[RosterRowErrorResponse]
    warnings: List[RosterRowErrorResponse] = Field(default_factory=list)
    created_accounts: List[ImportedStudentAccountResponse] = Field(default_factory=list)
    updated_accounts: List[UpdatedStudentAccountResponse] = Field(default_factory=list)


class SyllabusEntryRequest(BaseModel):
    session_date: date
    topic: str = Field(..., min_length=1, max_length=255, examples=["Límites y continuidad"])


class SyllabusEntryResponse(BaseModel):
    id: int
    course_id: int
    session_date: date
    topic: str


class SessionProposalResponse(BaseModel):
    session_date: date
    suggested_topic: Optional[str] = Field(
        None, description="Tema del sílabo para esa fecha; null si el curso no tiene sílabo cargado."
    )


class SessionStartRequest(BaseModel):
    topic: Optional[str] = Field(
        None, max_length=255,
        description="Tema confirmado o corregido por el docente. Si se omite, se usa el del sílabo (si existe).",
    )
    session_date: Optional[date] = Field(None, description="Si se omite, la fecha actual.")
    present_student_ids: Optional[List[int]] = Field(
        None, description="Presentes al iniciar. Si se omite, todos los estudiantes activos quedan presentes."
    )
    label: Optional[str] = Field(None, max_length=255, description="Etiqueta libre (opcional).")


class AttendanceEntryResponse(BaseModel):
    student_id: int
    external_ref: str
    display_name: str
    present: bool


class SessionDetailResponse(BaseModel):
    id: int
    course_id: int
    session_date: Optional[date]
    topic: Optional[str]
    label: Optional[str]
    created_at: datetime
    present_count: int
    total_count: int
    attendance: List[AttendanceEntryResponse]


class SessionSummaryResponse(BaseModel):
    id: int
    course_id: int
    session_date: Optional[date]
    topic: Optional[str]
    label: Optional[str]
    created_at: datetime


class StudentCourseResponse(BaseModel):
    course_id: int
    course_name: str
    cycle_id: Optional[int] = None
    cycle_name: Optional[str] = None
    cycle_starts_on: Optional[date] = None


class StudentWeekResponse(BaseModel):
    week_number: int = Field(..., ge=1, le=16)
    sessions: List[SessionSummaryResponse]


class StudentWeeksResponse(BaseModel):
    course_id: int
    cycle_starts_on: Optional[date] = None
    weeks: List[StudentWeekResponse]
    unassigned_sessions: List[SessionSummaryResponse] = Field(default_factory=list)


class StudentParticipationHistoryResponse(BaseModel):
    id: int
    course_id: int
    course_name: str
    session_date: Optional[date] = None
    topic: Optional[str] = None
    score: Optional[float] = None
    grade_visible: bool
    difficulty: int
    present: bool
    question: Optional[str] = None
    comment: Optional[str] = None
    created_at: datetime


class StudentLiveActivityHistoryResponse(BaseModel):
    activity_id: int
    course_id: int
    course_name: str
    activity_title: str
    source: Literal["live", "wayground"] = "live"
    activity_date: Optional[date] = None
    closed_at: Optional[datetime] = None
    points: int
    rank: int
    active_student_count: int
    participated: bool
    correct_answers: int
    question_count: int
    accuracy: Optional[str] = None


class StudentEvaluationCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("El nombre de la evaluación no puede estar vacío.")
        return cleaned


class StudentEvaluationResponse(BaseModel):
    id: int
    course_id: int
    title: str
    created_at: datetime


class EvaluationStudentResponse(BaseModel):
    result_id: Optional[int]
    evaluation_id: int
    student_id: int
    external_ref: str
    display_name: str
    score: Optional[float] = Field(None, ge=0, le=5)
    feedback: Optional[str] = None
    grade_visible: bool


class EvaluationStudentResultUpdate(BaseModel):
    score: Optional[float] = Field(None, ge=0, le=5)
    feedback: Optional[str] = Field(None, max_length=4000)
    grade_visible: bool = False

    @field_validator("feedback")
    @classmethod
    def _clean_feedback(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip() or None

    @model_validator(mode="after")
    def _published_result_has_content(self):
        if self.grade_visible and self.score is None and not self.feedback:
            raise ValueError("Agrega una nota o feedback antes de publicar el resultado.")
        return self


class StudentEvaluationHistoryResponse(BaseModel):
    result_id: int
    evaluation_id: int
    course_id: int
    course_name: str
    title: str
    score: Optional[float] = None
    feedback: Optional[str] = None
    created_at: datetime


class StudentReviewRequestCreate(BaseModel):
    participation_id: Optional[int] = Field(None, gt=0)
    evaluation_result_id: Optional[int] = Field(None, gt=0)
    reason: str = Field(..., min_length=1, max_length=2000)

    @model_validator(mode="after")
    def _one_target(self):
        if (self.participation_id is None) == (self.evaluation_result_id is None):
            raise ValueError("Indica una sola participación o evaluación para revisar.")
        return self

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El motivo no puede estar vacío.")
        return cleaned


class StudentReviewRequestStatusUpdate(BaseModel):
    status: Literal["pending", "in_review", "resolved"]
    resolution_comment: Optional[str] = Field(None, max_length=4000)
    revised_score: Optional[float] = Field(None, ge=0, le=5)

    @field_validator("resolution_comment")
    @classmethod
    def _clean_resolution_comment(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip() or None

    @model_validator(mode="after")
    def _resolved_requires_comment(self):
        if self.status == "resolved" and not self.resolution_comment:
            raise ValueError("Escribe la resolución antes de cerrar la solicitud.")
        return self


class StudentReviewRequestResponse(BaseModel):
    id: int
    participation_id: Optional[int]
    evaluation_result_id: Optional[int]
    course_id: int
    course_name: str
    student_name: str
    student_username: str
    reason: str
    status: Literal["pending", "in_review", "resolved"]
    target_name: str
    target_score: Optional[float] = None
    resolution_comment: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AttendanceMark(BaseModel):
    student_id: int = Field(..., gt=0)
    present: bool


class AttendanceUpdateRequest(BaseModel):
    attendance: List[AttendanceMark] = Field(..., min_length=1)


class StudentStateResponse(BaseModel):
    student_id: int
    alpha: float
    beta: float
    n_present: int
    n_selected: int
    estimated_need_probability: float = Field(
        ..., description="alpha / (alpha + beta): estimación puntual de 'necesita oportunidad', solo informativa."
    )


class SelectionEventResponse(BaseModel):
    id: int
    decision_run_id: int
    student_id: int
    present: bool
    selected: bool
    alpha_before: float
    beta_before: float
    alpha_after: float
    beta_after: float
    created_at: datetime


class RunSelectionRequest(BaseModel):
    present_student_ids: Optional[List[int]] = Field(
        None, min_length=1,
        description=(
            "Ids de los estudiantes presentes/elegibles. Si se omite, se usa la asistencia "
            "registrada en la sesión indicada por `class_session_id`."
        ),
    )
    k: int = Field(..., gt=0, description="Cantidad de estudiantes a seleccionar.")
    method: str = Field(
        "bayesian_fairness",
        description="Clave registrada en SelectorRegistry: roulette | weighted_softmax | bayesian_fairness.",
    )
    method_params: Optional[Dict[str, float]] = Field(
        None, description="Hiperparámetros de la estrategia; si se omite, se usan los de config/default.yaml."
    )
    class_session_id: Optional[int] = Field(
        None, gt=0, description="Reusar una sesión de clase ya creada; si se omite, se crea una nueva."
    )
    session_label: Optional[str] = Field(None, description="Etiqueta legible para la sesión (opcional).")
    request_id: Optional[str] = Field(
        None, description="Id de correlación externo (p. ej. el request id del cliente) para trazabilidad."
    )

    @model_validator(mode="after")
    def _need_present_or_session(self) -> "RunSelectionRequest":
        if self.present_student_ids is None and self.class_session_id is None:
            raise ValueError("Indica present_student_ids o una class_session_id con asistencia registrada.")
        return self


class DecisionResultResponse(BaseModel):
    decision_run_id: int
    class_session_id: int
    method_name: str
    considered_student_ids: List[int]
    selected_student_ids: List[int]
    created_at: datetime
    request_id: Optional[str] = None


class ParticipationEntryRequest(BaseModel):
    student_id: int = Field(..., gt=0)
    score: float = Field(..., ge=0, le=5)
    present: bool
    difficulty: int = Field(default=3, ge=1, le=5)
    grade_visible: bool = False
    question: Optional[str] = Field(None, max_length=1000)
    comment: Optional[str] = Field(None, max_length=1000)


class ParticipationBatchRequest(BaseModel):
    participations: List[ParticipationEntryRequest] = Field(..., min_length=1)


class ParticipationResponse(BaseModel):
    id: int
    decision_run_id: int
    student_id: int
    external_ref: str
    display_name: str
    score: float
    present: bool
    difficulty: int = Field(..., ge=1, le=5)
    grade_visible: bool
    created_at: datetime
    question: Optional[str] = None
    comment: Optional[str] = None
    voided: bool = False


class ParticipationCommentRequest(BaseModel):
    comment: Optional[str] = Field(None, max_length=1000)


class ParticipationVoidedRequest(BaseModel):
    voided: bool


class ParticipationGradeVisibilityRequest(BaseModel):
    grade_visible: bool


class StudentGroupRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    student_ids: List[int] = Field(default_factory=list)


class GroupPlanGenerateRequest(BaseModel):
    max_group_size: int = Field(..., ge=1, le=1000)
    name: Optional[str] = Field(None, max_length=255)


class ManualGroupPlanRequest(BaseModel):
    group_count: int = Field(..., ge=1, le=100)
    name: Optional[str] = Field(None, max_length=255)


class GroupPlanUpdateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    max_group_size: int = Field(..., ge=1, le=1000)
    groups: List[StudentGroupRequest] = Field(..., min_length=1, max_length=100)


class StudentGroupResponse(BaseModel):
    name: str
    student_ids: List[int]


class GroupPlanResponse(BaseModel):
    id: Optional[int] = None
    course_id: int
    name: str
    max_group_size: int
    groups: List[StudentGroupResponse]
    created_at: datetime


class FairnessMetricsResponse(BaseModel):
    course_id: int
    n_students: int
    gini: float
    cv: float
    std: float
    coverage: float


class GradeWeekResponse(BaseModel):
    number: int
    label: str
    start_on: date
    end_on: date


class StudentWeeklyGradesResponse(BaseModel):
    student_id: int
    external_ref: str
    display_name: str
    averages: List[Optional[float]]
    group_averages: List[Optional[float]]
    group_name: Optional[str] = None
    event_scores: List[Optional[float]]


class WeeklyGradesResponse(BaseModel):
    course_id: int
    cycle_id: int
    weeks: List[GradeWeekResponse]
    events: List[str]
    students: List[StudentWeeklyGradesResponse]


class GroupExpositionMemberRequest(BaseModel):
    student_id: int = Field(..., gt=0)
    present: bool
    # Vacío solo para integrantes ausentes (lo valida el servicio según la escala del curso).
    score: Optional[float] = None
    position: Optional[int] = Field(None, ge=1, le=1000)
    comment: Optional[str] = Field(None, max_length=1000)
    final_score: Optional[float] = None


class GroupExpositionCreateRequest(BaseModel):
    group_name: str = Field(..., min_length=1, max_length=255)
    group_score: float
    members: List[GroupExpositionMemberRequest] = Field(..., min_length=1, max_length=1000)
    group_plan_id: Optional[int] = Field(None, gt=0)
    class_session_id: Optional[int] = Field(None, gt=0)
    comment: Optional[str] = Field(None, max_length=1000)
    duration_seconds: Optional[int] = Field(None, ge=0, le=86400)
    event: str = "Formulación preliminar del problema"
    selected_id: Optional[int] = Field(None, gt=0)


class GroupExpositionUpdateRequest(BaseModel):
    group_score: float
    members: List[GroupExpositionMemberRequest] = Field(..., min_length=1, max_length=1000)
    comment: Optional[str] = Field(None, max_length=1000)
    duration_seconds: Optional[int] = Field(None, ge=0, le=86400)
    event: str = "Formulación preliminar del problema"


class GroupExpositionMemberResponse(BaseModel):
    student_id: int
    external_ref: str
    display_name: str
    present: bool
    score: Optional[float] = None
    position: Optional[int] = None
    comment: Optional[str] = None
    final_score: Optional[float] = None


class GroupExpositionResponse(BaseModel):
    id: int
    course_id: int
    group_name: str
    group_score: float
    members: List[GroupExpositionMemberResponse]
    created_at: datetime
    updated_at: datetime
    class_session_id: Optional[int] = None
    group_plan_id: Optional[int] = None
    plan_name: Optional[str] = None
    comment: Optional[str] = None
    duration_seconds: Optional[int] = None
    event: str
    selected_id: Optional[int] = None


class SelectedGroupExpositionRegisterRequest(BaseModel):
    group_name: str = Field(..., min_length=1, max_length=255)
    member_ids: List[int] = Field(..., min_length=1, max_length=1000)
    group_plan_id: Optional[int] = Field(None, gt=0)
    class_session_id: Optional[int] = Field(None, gt=0)


class SelectedGroupExpositionResponse(BaseModel):
    id: int
    course_id: int
    group_name: str
    member_ids: List[int]
    selected_at: datetime
    group_plan_id: Optional[int] = None
    class_session_id: Optional[int] = None


class WeeklyParticipationDetailResponse(BaseModel):
    id: int
    session_date: date
    occurred_at: datetime
    question: Optional[str] = None
    score: float
    comment: Optional[str] = None
    present: bool


class WeeklyParticipationDetailsResponse(BaseModel):
    course_id: int
    cycle_id: int
    student_id: int
    student_name: str
    week: int
    start_on: date
    end_on: date
    total: int
    participations: List[WeeklyParticipationDetailResponse]


class WeeklyGroupExpositionDetailResponse(BaseModel):
    id: int
    group_name: str
    group_score: float
    comment: Optional[str] = None
    session_date: date
    recorded_at: datetime
    present: bool
    individual_score: Optional[float] = None
    individual_comment: Optional[str] = None
    final_score: Optional[float] = None
    event: str = "Formulación preliminar del problema"


class WeeklyGroupExpositionDetailsResponse(BaseModel):
    course_id: int
    cycle_id: int
    student_id: int
    student_name: str
    week: int
    start_on: date
    end_on: date
    total: int
    expositions: List[WeeklyGroupExpositionDetailResponse]


class AvailableMethodsResponse(BaseModel):
    methods: List[str]


# --------------------------------------------------------------------------
# HU-A5 / HU-A6 / HU-A7 — Estructura institucional
# --------------------------------------------------------------------------


class InstitutionCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class InstitutionUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    enabled: Optional[bool] = None


class SpecialtyResponse(BaseModel):
    id: int
    faculty_id: int
    name: str
    enabled: bool
    cycle_count: int = 0


class FacultyResponse(BaseModel):
    id: int
    university_id: int
    name: str
    enabled: bool
    specialties: List[SpecialtyResponse] = Field(default_factory=list)


class UniversityResponse(BaseModel):
    id: int
    name: str
    enabled: bool
    faculties: List[FacultyResponse] = Field(default_factory=list)


# --------------------------------------------------------------------------
# Épica 7 — Actividades rápidas (HU-Q3 / HU-Q5; base de HU-Q1 / HU-Q2)
# --------------------------------------------------------------------------


class QuickQuestionRequest(BaseModel):
    """Pregunta corta. Con `options` es de opción múltiple (2 a 6
    alternativas, `correct_option` opcional con índice desde 0); sin
    `options` es de respuesta abierta."""

    prompt: str = Field(..., min_length=1, max_length=1000)
    options: Optional[List[str]] = Field(None, max_length=6)
    correct_option: Optional[int] = Field(None, ge=0)
    correct_options: Optional[List[int]] = Field(None, max_length=6)
    accepted_answers: Optional[List[str]] = Field(None, max_length=10)


class QuickActivityCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    class_session_id: Optional[int] = Field(None, gt=0)
    allow_multiple_responses: bool = False
    # `self_paced`: test a su ritmo dentro del rango de tiempo del docente.
    # `live`: quiz en vivo (una pregunta a la vez, tipo Kahoot/Quizizz).
    mode: Literal["self_paced", "live"] = "self_paced"
    question_seconds: Optional[int] = Field(None, ge=5, le=120)
    questions: List[QuickQuestionRequest] = Field(..., min_length=1, max_length=20)


class QuickActivityPublishRequest(BaseModel):
    duration_minutes: int = Field(10, ge=1, le=240)
    allow_multiple_responses: Optional[bool] = None


class QuickQuestionResponse(BaseModel):
    id: int
    position: int
    prompt: str
    options: Optional[List[str]] = None
    correct_option: Optional[int] = None
    correct_options: List[int] = Field(default_factory=list)
    accepted_answers: List[str] = Field(default_factory=list)


class QuickActivityResponse(BaseModel):
    id: int
    course_id: int
    class_session_id: Optional[int] = None
    title: str
    status: Literal["draft", "published", "closed"]
    # `open` (acepta respuestas), `expired` (venció), `draft` o `closed`.
    availability: Literal["draft", "open", "expired", "closed"]
    join_code: Optional[str] = None
    join_url: Optional[str] = None
    published_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    allow_multiple_responses: bool = False
    mode: Literal["self_paced", "live"] = "self_paced"
    question_seconds: Optional[int] = None
    live_phase: Optional[Literal["lobby", "question", "reveal", "finished"]] = None
    created_at: datetime
    response_count: int = 0
    questions: List[QuickQuestionResponse]


class WaygroundActivityCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    external_url: str = Field(..., min_length=1, max_length=2048)
    activity_date: Optional[date] = None


class WaygroundActivityResponse(BaseModel):
    id: int
    course_id: int
    title: str
    external_url: str
    activity_date: date
    created_at: datetime
    imported_at: Optional[datetime] = None
    imported_student_count: int = 0
    is_imported: bool = False


class WaygroundStudentMatchResponse(BaseModel):
    student_id: int
    student_code: str
    student_name: str


class WaygroundPreviewRowResponse(BaseModel):
    source_row: int
    source_name: str
    points: int
    score: Optional[str] = None
    accuracy: Optional[str] = None
    source_rank: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    questions_attempted: Optional[str] = None
    correct: Optional[str] = None
    yet_to_be_graded: Optional[str] = None
    partially_correct: Optional[str] = None
    incorrect: Optional[str] = None
    ungraded: Optional[str] = None
    unattempted: Optional[str] = None
    time_taken: Optional[str] = None
    reported_points: Optional[str] = None
    total_points: Optional[str] = None
    started_at: Optional[str] = None
    info: Optional[str] = None
    accommodations: Optional[str] = None
    suggested_student_id: Optional[int] = None
    match_status: Literal["matched", "needs_review"]
    student_id: Optional[int] = None
    student_code: Optional[str] = None
    student_name: Optional[str] = None


class WaygroundImportPreviewResponse(BaseModel):
    activity: WaygroundActivityResponse
    point_field: str
    sheet_name: str
    students: List[WaygroundStudentMatchResponse]
    rows: List[WaygroundPreviewRowResponse]


class WaygroundImportedResultResponse(BaseModel):
    student_id: int
    student_code: str
    student_name: str
    source_name: str
    points: int
    score: Optional[str] = None
    accuracy: Optional[str] = None
    source_rank: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    questions_attempted: Optional[str] = None
    correct: Optional[str] = None
    yet_to_be_graded: Optional[str] = None
    partially_correct: Optional[str] = None
    incorrect: Optional[str] = None
    ungraded: Optional[str] = None
    unattempted: Optional[str] = None
    time_taken: Optional[str] = None
    reported_points: Optional[str] = None
    total_points: Optional[str] = None
    started_at: Optional[str] = None
    info: Optional[str] = None
    accommodations: Optional[str] = None


class WaygroundResultsResponse(BaseModel):
    activity: WaygroundActivityResponse
    results: List[WaygroundImportedResultResponse]


class QuickAnswerResponse(BaseModel):
    question_id: int
    answer_text: Optional[str] = None
    selected_option: Optional[int] = None
    selected_options: List[int] = Field(default_factory=list)
    is_correct: Optional[bool] = None
    points: Optional[int] = None
    response_ms: Optional[int] = None


class QuickActivityStudentResponse(BaseModel):
    id: int
    student_id: int
    student_code: str
    student_name: str
    user_id: int
    attempt: int
    submitted_at: datetime
    answers: List[QuickAnswerResponse]


class QuickActivityResponsesResponse(BaseModel):
    activity: QuickActivityResponse
    enrolled_count: int
    respondent_count: int
    responses: List[QuickActivityStudentResponse]


class QuickActivityJoinRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)


class StudentQuickQuestionResponse(BaseModel):
    id: int
    position: int
    prompt: str
    options: Optional[List[str]] = None


class StudentQuickActivityResponse(BaseModel):
    id: int
    title: str
    course_id: int
    course_name: str
    join_code: str
    expires_at: datetime
    allow_multiple_responses: bool
    mode: Literal["self_paced", "live"] = "self_paced"
    question_seconds: Optional[int] = None
    previous_attempts: int
    questions: List[StudentQuickQuestionResponse]


class QuickAnswerRequest(BaseModel):
    question_id: int
    answer_text: Optional[str] = Field(None, max_length=2000)
    selected_option: Optional[int] = Field(None, ge=0)


class QuickActivitySubmitRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    answers: List[QuickAnswerRequest] = Field(..., min_length=1, max_length=20)


class QuickActivitySubmitResponse(BaseModel):
    response_id: int
    activity_id: int
    activity_title: str
    attempt: int
    submitted_at: datetime
    answered_count: int
    can_submit_again: bool


class StudentQuickSubmissionResponse(BaseModel):
    response_id: int
    activity_id: int
    activity_title: str
    course_id: int
    course_name: str
    attempt: int
    submitted_at: datetime


# --------------------------------------------------------------------------
# Quiz en vivo
# --------------------------------------------------------------------------

LivePhase = Literal["lobby", "question", "reveal", "finished"]


class LiveQuestionResponse(BaseModel):
    id: int
    position: int
    prompt: str
    options: Optional[List[str]] = None
    correct_option: Optional[int] = None
    correct_options: List[int] = Field(default_factory=list)
    accepted_answers: List[str] = Field(default_factory=list)
    kind: Literal["choice", "open"] = "choice"
    pick_count: int = 1


class LiveStudentQuestionResponse(BaseModel):
    id: int
    position: int


class LiveParticipantResponse(BaseModel):
    student_name: str
    student_code: str


class LiveRankingRow(BaseModel):
    rank: int
    student_name: str
    student_code: str
    points: int
    correct: int
    incorrect: int
    unanswered: int


class LiveStudentRankingRow(BaseModel):
    rank: int
    student_name: str
    points: int
    correct: int
    incorrect: int
    unanswered: int


class CumulativeLiveRankingStudent(BaseModel):
    rank: int
    student_id: int
    student_name: str
    points: int


class CumulativeLiveRankingPeriod(BaseModel):
    code: Literal["apertura", "clausura", "total"]
    available: bool
    start_week: Optional[int] = None
    end_week: Optional[int] = None
    quiz_count: int
    student_count: int
    students: List[CumulativeLiveRankingStudent]


class StudentLiveRankingPeriod(BaseModel):
    code: Literal["apertura", "clausura", "total"]
    available: bool
    start_week: Optional[int] = None
    end_week: Optional[int] = None
    quiz_count: int
    rank: Optional[int] = None
    points: Optional[int] = None
    message: Optional[str] = None


class CumulativeLiveRankingResponse(BaseModel):
    view: Literal["teacher", "student"]
    course_id: int
    course_name: str
    current_week: Optional[int] = None
    cycle_week_count: int
    phase: Literal[
        "apertura",
        "exam",
        "clausura",
        "not_started",
        "cycle_not_configured",
        "cycle_finished",
    ]
    message: Optional[str] = None
    rank: Optional[int] = None
    student_count: int
    student_periods: List[StudentLiveRankingPeriod] = Field(default_factory=list)
    periods: List[CumulativeLiveRankingPeriod]


class LiveTeacherStateResponse(BaseModel):
    activity: QuickActivityResponse
    phase: LivePhase
    finished_at: Optional[datetime] = None
    server_time: datetime
    position: Optional[int] = None
    question_count: int
    remaining_ms: int
    participant_count: int
    participants: List[LiveParticipantResponse]
    question: Optional[LiveQuestionResponse] = None
    answered_count: int
    # Respuestas por alternativa; solo al cerrar la pregunta.
    distribution: Optional[List[int]] = None
    text_answers: List[dict] = Field(default_factory=list)
    leaderboard: List[LiveRankingRow]
    result_email_status: Optional[
        Literal["queued",
        "disabled", "already_sent", "sent", "partial_failure", "failed", "no_recipients"
    ]] = None
    result_emails_sent: int = 0
    result_emails_skipped: int = 0
    result_emails_failed: int = 0


class LiveStudentStateResponse(BaseModel):
    activity_id: int
    title: str
    phase: LivePhase
    finished_at: Optional[datetime] = None
    server_time: datetime
    position: Optional[int] = None
    question_count: int
    question_seconds: Optional[int] = None
    remaining_ms: int
    question: Optional[LiveStudentQuestionResponse] = None
    option_count: Optional[int] = None
    answered: bool
    selected_option: Optional[int] = None
    correct_option: Optional[int] = None
    correct_options: List[int] = Field(default_factory=list)
    accepted_answers: List[str] = Field(default_factory=list)
    kind: Optional[Literal["choice", "open"]] = None
    pick_count: Optional[int] = None
    selected_options: List[int] = Field(default_factory=list)
    answer_text: Optional[str] = None
    is_correct: Optional[bool] = None
    points: Optional[int] = None
    total_points: Optional[int] = None
    rank: Optional[int] = None
    participant_count: int
    podium: List[LiveRankingRow]
    leaderboard: List[LiveStudentRankingRow] = Field(default_factory=list)


class LiveAdvanceRequest(BaseModel):
    """Lo que mostraba la pantalla del docente al pulsar el botón."""
    from_phase: Optional[LivePhase] = None
    from_position: Optional[int] = None


class LiveAnswerRequest(BaseModel):
    question_id: int
    selected_option: Optional[int] = Field(None, ge=0, le=3)
    selected_options: Optional[List[int]] = Field(None, max_length=4)
    answer_text: Optional[str] = Field(None, max_length=2000)


class LiveAnswerResponse(BaseModel):
    question_id: int
    selected_option: Optional[int] = None
    selected_options: List[int] = Field(default_factory=list)
    answer_text: Optional[str] = None


# --------------------------------------------------------------------------
# HU-Q4 — Resultados de la actividad rápida
# --------------------------------------------------------------------------


class QuickOpenAnswerResponse(BaseModel):
    student_name: str
    student_code: str
    answer_text: str
    is_correct: Optional[bool] = None


class QuickQuestionResultResponse(BaseModel):
    id: int
    position: int
    prompt: str
    kind: Literal["choice", "open"]
    options: Optional[List[str]] = None
    correct_option: Optional[int] = None
    correct_options: List[int] = Field(default_factory=list)
    accepted_answers: List[str] = Field(default_factory=list)
    answered_count: int
    distribution: Optional[List[int]] = None
    correct_count: Optional[int] = None
    # Aciertos / estudiantes que participaron (0–1); None si no se califica.
    correct_rate: Optional[float] = None
    open_answers: List[QuickOpenAnswerResponse] = Field(default_factory=list)


class QuickStudentResultResponse(BaseModel):
    student_name: str
    student_code: str
    attempt: int
    answered_count: int
    correct_count: Optional[int] = None
    score_rate: Optional[float] = None
    points: Optional[int] = None


class QuickActivityResultsResponse(BaseModel):
    activity: QuickActivityResponse
    enrolled_count: int
    respondent_count: int
    participation_rate: Optional[float] = None
    scored_question_count: int
    open_question_count: int
    group_score: Optional[float] = None
    comprehension_level: Optional[Literal["alto", "medio", "bajo"]] = None
    hardest_question_position: Optional[int] = None
    questions: List[QuickQuestionResultResponse]
    students: List[QuickStudentResultResponse]

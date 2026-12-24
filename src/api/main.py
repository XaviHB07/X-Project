"""Aplicación FastAPI: expone `SelectionService` y `FairnessMetricsService`
como una API REST.

Cómo correrla:

    uvicorn src.api.main:app --reload
    # o, de forma equivalente:
    python scripts/run_api.py

Documentación interactiva autogenerada disponible en /docs (Swagger UI)
y /redoc una vez levantado el servidor.

Diseño: cada endpoint hace tres cosas y nada más: (1) validar la forma
del request vía los esquemas Pydantic de `schemas.py`, (2) llamar a la
capa de servicios/repositorios, (3) traducir el resultado o la excepción
de dominio a una respuesta HTTP. La lógica de negocio real vive en
`src/services` y `src/strategies`.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import secrets
from pathlib import Path
from typing import List, Optional

import logging
import time
import uuid

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from urllib.parse import quote

from sqlalchemy.exc import IntegrityError

from src.domain.entities import GroupExpositionMemberEntry, StudentGroup
from src.api.dependencies import (
    current_user,
    get_fairness_service,
    get_group_exposition_service,
    get_group_planning_service,
    get_grade_analysis_service,
    get_material_service,
    get_roster_service,
    get_selection_service,
    get_session_service,
    new_unit_of_work,
    require_admin,
    require_class_session_access,
    require_course_access,
    require_student_access,
)
from src.api.schemas import (
    AcademicCycleCreateRequest,
    AcademicCycleResponse,
    AcademicCycleStartDateRequest,
    AcademicCycleUpdateRequest,
    AuthenticatedUserResponse,
    AttendanceEntryResponse,
    AttendanceUpdateRequest,
    AvailableMethodsResponse,
    CourseCreateRequest,
    CourseMaterialResponse,
    CourseResponse,
    CourseUpdateRequest,
    FacultyResponse,
    InstitutionCreateRequest,
    InstitutionUpdateRequest,
    LiveAdvanceRequest,
    LiveAnswerRequest,
    LiveAnswerResponse,
    CumulativeLiveRankingResponse,
    LiveStudentStateResponse,
    LiveTeacherStateResponse,
    QuickActivityCreateRequest,
    QuickActivityJoinRequest,
    QuickActivityPublishRequest,
    QuickActivityResponse,
    QuickActivityResponsesResponse,
    QuickActivityResultsResponse,
    QuickActivitySubmitRequest,
    QuickActivitySubmitResponse,
    WaygroundActivityCreateRequest,
    WaygroundActivityResponse,
    WaygroundImportPreviewResponse,
    WaygroundResultsResponse,
    SpecialtyResponse,
    StudentQuickActivityResponse,
    StudentQuickSubmissionResponse,
    UniversityResponse,
    ExposureTimeSettingsRequest,
    ExposureTimeSettingsResponse,
    DecisionResultResponse,
    FairnessMetricsResponse,
    WeeklyGradesResponse,
    WeeklyParticipationDetailsResponse,
    GroupExpositionCreateRequest,
    GroupExpositionResponse,
    GroupExpositionUpdateRequest,
    WeeklyGroupExpositionDetailsResponse,
    GroupPlanGenerateRequest,
    GroupPlanResponse,
    GroupPlanUpdateRequest,
    ManualGroupPlanRequest,
    SelectedGroupExpositionRegisterRequest,
    SelectedGroupExpositionResponse,
    LoginRequest,
    ParticipationBatchRequest,
    ParticipationCommentRequest,
    ParticipationGradeVisibilityRequest,
    ParticipationResponse,
    RosterImportResponse,
    RosterRowErrorResponse,
    RunSelectionRequest,
    SelectionEventResponse,
    SessionDetailResponse,
    SessionProposalResponse,
    SessionStartRequest,
    SessionSummaryResponse,
    StudentGroupResponse,
    StudentEnrollRequest,
    StudentEnrollmentResponse,
    StudentResponse,
    StudentAccountCreateRequest,
    StudentAccountCreatedResponse,
    StudentAccountResponse,
    StudentCourseResponse,
    StudentEvaluationCreate,
    StudentEvaluationHistoryResponse,
    StudentLiveActivityHistoryResponse,
    StudentEvaluationResponse,
    EvaluationStudentResponse,
    EvaluationStudentResultUpdate,
    StudentParticipationHistoryResponse,
    StudentReviewRequestCreate,
    StudentReviewRequestResponse,
    StudentReviewRequestStatusUpdate,
    StudentWeekResponse,
    StudentWeeksResponse,
    StudentStateResponse,
    StudentUpdateRequest,
    ParticipationVoidedRequest,
    TeacherAssignmentResponse,
    TeacherActiveRequest,
    TeacherCreatedResponse,
    TeacherCreateRequest,
    TeacherCourseAssignmentRequest,
    TeacherUpdateRequest,
    PasswordChangeRequest,
    TemporaryPasswordResponse,
    SyllabusEntryRequest,
    SyllabusEntryResponse,
)
from src.repositories.interfaces import (
    AcademicCycleInUseError,
    CourseInUseError,
    DuplicateAcademicCycleError,
    DuplicateCourseCodeError,
    DuplicateStudentError,
    InvalidParticipationStudentError,
    ParticipationDecisionNotFoundError,
    UnitOfWork,
)
from src import settings
from src.services.bootstrap import build_app_context
from src.services.auth_service import AuthenticatedUser, WeakPasswordError, WrongCurrentPasswordError
from src.services.audit_log import audit
from src.services.grade_audit import history_for_course
from src.api.middleware import SecurityMiddleware, apply_security_headers, client_ip
from src.services.rate_limit_service import RateLimitedError
from src.services.auth_service import (
    ROLE_ADMIN,
    ROLE_STUDENT,
    ROLE_TEACHER,
    TemporaryPasswordExpiredError,
    hash_temporary_password,
    new_initial_password,
)
from src.services.errors import (
    CourseDisabledError,
    CourseNotFoundError,
    InvalidAttendanceError,
    InvalidSelectionStudentsError,
    SessionNotFoundError,
    StudentNotFoundError,
)
from src.services.group_exposition_service import (
    GroupExpositionNotFoundError,
    GroupExpositionService,
    InvalidGroupExpositionError,
)
from src.services.group_planning_service import (
    GroupPlanNotFoundError,
    GroupPlanningService,
    InvalidGroupPlanError,
)
from src.services.grade_analysis_service import GradeAnalysisError, GradeAnalysisService
from src.services.material_service import (
    MAX_MATERIAL_FILE_BYTES,
    CourseMaterialNotFoundError,
    CourseMaterialService,
    MaterialFormatError,
    MaterialQuotaExceededError,
)
from src.services.institution_service import (
    DuplicateInstitutionError,
    InstitutionDisabledError,
    InstitutionInUseError,
    InstitutionNotFoundError,
)
from src.services.quick_activity_service import (
    ActivityNotAvailableError,
    AlreadyRespondedError,
    InvalidJoinCodeError,
    InvalidQuickActivityError,
    NotEnrolledInCourseError,
    QuickActivityNotFoundError,
    QuickActivityStateError,
)
from src.services.wayground_service import (
    MAX_IMPORT_FILE_BYTES,
    WaygroundActivityNotFoundError,
    WaygroundActivityStateError,
    WaygroundImportError,
)
from src.services.roster_import import MAX_FILE_BYTES, RosterFormatError
from src.services.roster_service import RosterAlreadyImportedError
from src.services.session_service import SessionDetail
from src.services.selection_service import NoEligibleStudentsError, NoClassSessionError
from src.strategies.registry import (
    InvalidSelectorParametersError,
    SelectorRegistry,
    UnknownSelectorError,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Se construye el contexto de aplicación (config + conexión a base de
    # datos + servicios) UNA sola vez al arrancar, y se cuelga de
    # `app.state` para que `dependencies.py` lo reparta por request sin
    # reconstruir nada. Ver src/services/bootstrap.py.
    settings.validate_startup()
    app.state.app_context = build_app_context()
    yield


app = FastAPI(
    title="Selección Inteligente — Bayesian Fairness Bandit",
    description=(
        "API de producción para el sistema de selección equitativa de estudiantes. "
        "Ver el README del proyecto para el diseño completo (Strategy, Repository, "
        "Unit of Work) y la discusión de por qué esto reemplaza a 'guardar todo en "
        "memoria durante una corrida de simulación'."
    ),
    version="2.0.0",
    lifespan=lifespan,
    # SEG-07 (H-023): la documentación interactiva no se publica en producción.
    docs_url=None if settings.is_production() else "/docs",
    redoc_url=None if settings.is_production() else "/redoc",
    openapi_url=None if settings.is_production() else "/openapi.json",
)

STATIC_DIR = Path(__file__).with_name("static")
app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")


@app.get("/", include_in_schema=False)
def frontend() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


_LOG = logging.getLogger("lobo.api")


# REN-04: compresión de la interfaz y de las respuestas JSON grandes.
app.add_middleware(GZipMiddleware, minimum_size=1000)
# La última que se añade es la más externa: protege también a la anterior.
app.add_middleware(SecurityMiddleware)


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception) -> JSONResponse:
    """SEG-09: ninguna excepción llega al cliente con detalles; queda en el
    registro con una referencia que el usuario puede comunicar."""
    reference = uuid.uuid4().hex[:12]
    _LOG.error("error_no_controlado ref=%s %s %s", reference, request.method, request.url.path, exc_info=exc)
    response = JSONResponse({"detail": f"Error interno. Referencia: {reference}"}, status_code=500)
    # Esta respuesta se genera fuera de SecurityMiddleware.
    apply_security_headers(response.headers, request.url.path)
    return response


@app.get("/health", tags=["infraestructura"])
def health() -> dict:
    """Vida del proceso (la usa el proveedor). No consulta la base. `docs`
    indica a la interfaz si debe mostrar el enlace a la documentación."""
    return {"status": "ok", "docs": app.docs_url is not None}


@app.get("/ready", tags=["infraestructura"])
def ready(request: Request) -> JSONResponse:
    """INF-02 (H-027): disponibilidad real, con una consulta mínima a la base.
    Pensada para un monitor externo; no expone datos."""
    from sqlalchemy import text as _sql

    try:
        engine = request.app.state.app_context.auth_service._session_factory.engine
        with engine.connect() as connection:
            connection.execute(_sql("SELECT 1"))
    except Exception:   # noqa: BLE001 - cualquier fallo de la base es "no disponible"
        _LOG.exception("ready: la base de datos no responde")
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ok"})


DEVICE_COOKIE = "aula_device"


def _actor_id(request: Request) -> Optional[int]:
    user = getattr(request.state, "authenticated_user", None)
    return user.id if user is not None else None


def _too_many(exc: RateLimitedError, message: str) -> HTTPException:
    minutes = max(1, round(exc.retry_after / 60))
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"{message} Vuelve a intentarlo en {minutes} minuto{'s' if minutes != 1 else ''}.",
        headers={"Retry-After": str(exc.retry_after)},
    )


# REN-03 (H-013): el hash de contraseñas tiene sus propios hilos. Si los
# ingresos en espera usaran los hilos comunes, una ráfaga dejaría sin turno al
# resto de peticiones (p. ej. al quiz en vivo de otra clase).
_PASSWORD_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="claves")


async def _in_password_pool(function, *args):
    return await asyncio.get_running_loop().run_in_executor(_PASSWORD_POOL, function, *args)


@app.post("/auth/login", response_model=AuthenticatedUserResponse, tags=["autenticación"])
async def login(payload: LoginRequest, request: Request, response: Response) -> AuthenticatedUserResponse:
    started = time.monotonic()
    try:
        return await _in_password_pool(_login, payload, request, response)
    except HTTPException:
        # La espera no ocupa CPU ni hilos.
        await asyncio.sleep(max(0.0, settings.login_failure_floor_ms() / 1000 - (time.monotonic() - started)))
        raise


def _login(payload: LoginRequest, request: Request, response: Response) -> AuthenticatedUserResponse:
    ctx = request.app.state.app_context
    username = payload.username.strip()
    ip = client_ip(request)
    device_cookie = request.cookies.get(DEVICE_COOKIE)
    account_id = ctx.auth_service.user_id_for_login(username)
    trusted = ctx.auth_service.is_trusted_device(account_id, device_cookie)
    device_id = hashlib.sha256(device_cookie.encode("utf-8", "ignore")).hexdigest()[:24] if trusted else None
    # SEG-02: se comprueba el límite ANTES de calcular el hash.
    try:
        ctx.rate_limit_service.check_login(username, ip, device_id)
    except RateLimitedError as exc:
        audit("login_bloqueado", usuario=username, ip=ip, alcance=exc.scope, espera_s=exc.retry_after)
        raise _too_many(exc, "Demasiados intentos fallidos.") from None
    try:
        new_device = None if trusted else secrets.token_urlsafe(32)
        result = ctx.auth_service.login(username, payload.password, device_token=new_device)
    except TemporaryPasswordExpiredError:
        audit("login_clave_temporal_vencida", usuario=username, ip=ip)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "La contraseña temporal venció. Solicita un restablecimiento a tu docente o al Administrador.",
        ) from None
    if result is None:
        ctx.rate_limit_service.record_login_failure(username, ip, device_id)
        audit("login_fallido", usuario=username, ip=ip, dispositivo_conocido=trusted)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos.")
    token, user = result
    ctx.rate_limit_service.clear_login_failures(username, ip, device_id)
    audit("login_correcto", usuario_id=user.id, usuario=user.username, rol=user.role, ip=ip)
    response.set_cookie(
        "aula_session",
        token,
        max_age=12 * 60 * 60,
        httponly=True,
        secure=settings.cookie_secure(),
        samesite="strict",
        path="/",
    )
    if new_device is not None:
        # Dispositivo de confianza: evita que los fallos de un tercero contra
        # este usuario le impidan entrar desde su propio navegador.
        response.set_cookie(
            DEVICE_COOKIE, new_device, max_age=180 * 24 * 60 * 60, httponly=True,
            secure=settings.cookie_secure(), samesite="strict", path="/auth",
        )
    return AuthenticatedUserResponse(**user.__dict__)


@app.get("/auth/me", response_model=AuthenticatedUserResponse, tags=["autenticación"])
def who_am_i(user: AuthenticatedUser = Depends(current_user)) -> AuthenticatedUserResponse:
    return AuthenticatedUserResponse(**user.__dict__)


@app.post(
    "/auth/change-password",
    response_model=AuthenticatedUserResponse,
    tags=["autenticación"],
)
async def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> AuthenticatedUserResponse:
    return await _in_password_pool(_change_password, payload, request, user)


def _change_password(
    payload: PasswordChangeRequest, request: Request, user: AuthenticatedUser
) -> AuthenticatedUserResponse:
    ctx = request.app.state.app_context
    key = f"cambio:{user.id}"
    try:
        ctx.rate_limit_service.hit("password", key, settings.login_max_failures(),
                                   settings.login_window_minutes() * 60, record=False)
        updated = ctx.auth_service.change_password(
            user.id,
            payload.new_password,
            request.cookies.get("aula_session"),
            current_password=payload.current_password,
        )
    except RateLimitedError as exc:
        raise _too_many(exc, "Demasiados intentos con una contraseña actual incorrecta.") from None
    except WrongCurrentPasswordError:
        ctx.rate_limit_service.record("password", key)
        audit("cambio_clave_rechazado", usuario_id=user.id, ip=client_ip(request), motivo="clave actual incorrecta")
        raise HTTPException(status.HTTP_403_FORBIDDEN, "La contraseña actual no es correcta.") from None
    except WeakPasswordError as exc:
        raise HTTPException(422, str(exc)) from exc
    audit("cambio_clave", usuario_id=user.id, ip=client_ip(request))
    return AuthenticatedUserResponse(**updated.__dict__)


@app.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT, tags=["autenticación"])
def logout(request: Request, response: Response) -> None:
    request.app.state.app_context.auth_service.logout(request.cookies.get("aula_session"))
    response.delete_cookie(
        "aula_session",
        path="/",
        httponly=True,
        secure=settings.cookie_secure(),
        samesite="strict",
    )


# Fecha de reserva para `created_at` en filas heredadas de una base anterior
# al Sprint 1, donde la columna admitia NULL. Ver `_student_response`.
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


@app.get(
    "/methods", response_model=AvailableMethodsResponse, tags=["infraestructura"],
    dependencies=[Depends(current_user)],
)
def list_methods() -> AvailableMethodsResponse:
    """Estrategias de selección registradas y disponibles para usar en
    `POST /courses/{course_id}/sessions/select`.
    """
    return AvailableMethodsResponse(methods=SelectorRegistry.available())


def _student_response(s) -> StudentResponse:
    return StudentResponse(
        id=s.id, course_id=s.course_id, external_ref=s.external_ref,
display_name=s.display_name,
        # `created_at` puede venir en None en una base creada antes del
        # Sprint 1: la migracion de `bootstrap.py` aniade las columnas nuevas
        # (students.active, class_sessions.session_date/topic), pero NO rellena
        # created_at en las filas que ya existian, porque en el esquema
        # anterior se permitia que fuera NULL.
        #
        # Sin este defecto, toda la API devolvio 500 al abrir un curso
        # importado de una instalacion previa. Se resuelve con la epoca: es
        # una fecha verosimil y, sobre todo, el campo es obligatorio en el
        # esquema nuevo, asi que no puede quedar en null.
        created_at=s.created_at or _EPOCH,
        active=s.active,
        # Telefono y email llegan de la carga de estudiantes (HU-C1). Son
        # opcionales: un estudiante importado antes de que existieran esas
        # columnas los tiene en None, y eso tiene que ser valido.
        phone_number=s.phone_number, email=s.email,
        user_id=s.user_id,
        roster_number=s.roster_number,
        specialty=s.specialty,
        student_condition=s.student_condition,
        times_repeated=s.times_repeated,
    )


def _course_response(course) -> CourseResponse:
    return CourseResponse(
        id=course.id,
        name=course.name,
        created_at=course.created_at,
        cycle_id=course.cycle_id,
        roster_imported=course.roster_imported_at is not None,
        code=course.code,
        enabled=course.enabled,
    )


def _session_detail_response(detail: SessionDetail) -> SessionDetailResponse:
    session = detail.session
    return SessionDetailResponse(
        id=session.id,
        course_id=session.course_id,
        session_date=session.session_date,
        topic=session.topic,
        label=session.label,
        created_at=session.created_at,
        present_count=detail.present_count,
        total_count=len(detail.attendance),
        attendance=[
            AttendanceEntryResponse(
                student_id=a.student_id, external_ref=a.external_ref,
                display_name=a.display_name, present=a.present,
            )
            for a in detail.attendance
        ],
    )


# --------------------------------------------------------------------------
# Cursos
# --------------------------------------------------------------------------


def _institution_service(request: Request):
    return request.app.state.app_context.institution_service


def _selectable_specialty(request: Request, specialty_id: int) -> dict:
    """HU-C2: valida que la especialidad exista y esté habilitada (junto con
    su facultad y universidad) antes de usarla en un ciclo."""
    try:
        return _institution_service(request).require_selectable_specialty(specialty_id)
    except InstitutionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InstitutionDisabledError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


def _cycle_contexts(request: Request, cycles) -> dict:
    contexts = _institution_service(request).specialty_contexts(
        cycle.specialty_id for cycle in cycles
    )
    return {
        cycle.id: contexts.get(cycle.specialty_id)
        for cycle in cycles
        if cycle.specialty_id in contexts
    }


def _require_cycle_editor(user: AuthenticatedUser) -> AuthenticatedUser:
    """HU-C3: el docente gestiona sus ciclos; el Administrador conserva el
    acceso completo. Los estudiantes no gestionan ciclos."""
    if user.role not in (ROLE_ADMIN, ROLE_TEACHER):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Solo docentes y administradores gestionan ciclos."
        )
    return user


def _can_manage_cycle(user: AuthenticatedUser, cycle) -> bool:
    if user.role == ROLE_ADMIN:
        return True
    return user.role == ROLE_TEACHER and cycle.owner_teacher_id == user.id


def _cycle_response(
    cycle, user: AuthenticatedUser, course_count: int, context: Optional[dict] = None
) -> AcademicCycleResponse:
    context = context or {}
    return AcademicCycleResponse(
        specialty_id=cycle.specialty_id,
        faculty_id=context.get("faculty_id"),
        university_id=context.get("university_id"),
        specialty_name=context.get("specialty_name"),
        faculty_name=context.get("faculty_name"),
        university_name=context.get("university_name"),
        id=cycle.id,
        name=cycle.name,
        created_at=cycle.created_at,
        starts_on=cycle.starts_on,
        ends_on=cycle.ends_on,
        enabled=cycle.enabled,
        owner_teacher_id=cycle.owner_teacher_id,
        course_count=course_count,
        can_manage=_can_manage_cycle(user, cycle),
    )


def _managed_cycle_or_error(uow: UnitOfWork, cycle_id: int, user: AuthenticatedUser):
    cycle = uow.cycles.get(cycle_id)
    if cycle is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Ciclo {cycle_id} no encontrado.")
    if not _can_manage_cycle(user, cycle):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Solo el docente que creó el ciclo puede modificarlo."
        )
    return cycle


@app.post(
    "/cycles",
    response_model=AcademicCycleResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["ciclos"],
)
def create_cycle(
    payload: AcademicCycleCreateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> AcademicCycleResponse:
    """HU-C3: registra un ciclo académico. Si lo crea un docente, queda
    como dueño; si lo crea el Administrador, el ciclo no tiene dueño."""
    _require_cycle_editor(user)
    owner_id = user.id if user.role == ROLE_TEACHER else None
    context = (
        _selectable_specialty(request, payload.specialty_id)
        if payload.specialty_id is not None else None
    )
    try:
        with uow:
            cycle = uow.cycles.create(
                payload.name,
                starts_on=payload.starts_on,
                ends_on=payload.ends_on,
                owner_teacher_id=owner_id,
                specialty_id=payload.specialty_id,
            )
            uow.commit()
    except DuplicateAcademicCycleError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _cycle_response(cycle, user, course_count=0, context=context)


@app.patch(
    "/cycles/{cycle_id}",
    response_model=AcademicCycleResponse,
    tags=["ciclos"],
)
def update_cycle(
    cycle_id: int,
    payload: AcademicCycleUpdateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> AcademicCycleResponse:
    """HU-C3: modifica nombre, fechas o estado (habilitado/deshabilitado)
    del ciclo. Deshabilitar lo da de baja sin borrarlo."""
    _require_cycle_editor(user)
    sent = payload.model_fields_set
    if "name" in sent and payload.name is None:
        raise HTTPException(422, "El nombre no puede quedar vacío.")
    if "starts_on" in sent and payload.starts_on is None:
        raise HTTPException(
            422, "La fecha de inicio no puede quedar vacía."
        )
    if "specialty_id" in sent and payload.specialty_id is not None:
        _selectable_specialty(request, payload.specialty_id)   # SEG-09 (H-020): debe existir
    try:
        with uow:
            current = _managed_cycle_or_error(uow, cycle_id, user)
            new_starts = payload.starts_on if "starts_on" in sent else current.starts_on
            new_ends = payload.ends_on if "ends_on" in sent else current.ends_on
            if new_starts and new_ends and new_ends < new_starts:
                raise HTTPException(
                    422,
                    "La fecha de fin no puede ser anterior a la fecha de inicio.",
                )
            cycle = uow.cycles.update(
                cycle_id,
                name=payload.name,
                starts_on=payload.starts_on,
                ends_on=payload.ends_on,
                enabled=payload.enabled,
                clear_ends_on="ends_on" in sent and payload.ends_on is None,
                specialty_id=payload.specialty_id,
            )
            course_count = uow.cycles.count_courses(cycle_id)
            uow.commit()
    except DuplicateAcademicCycleError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _cycle_response(cycle, user, course_count, _cycle_contexts(request, [cycle]).get(cycle.id))


@app.delete(
    "/cycles/{cycle_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["ciclos"],
)
def delete_cycle(
    cycle_id: int,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> Response:
    """HU-C3: la eliminación definitiva solo procede si el ciclo no tiene
    cursos asociados; en otro caso debe deshabilitarse."""
    _require_cycle_editor(user)
    try:
        with uow:
            _managed_cycle_or_error(uow, cycle_id, user)
            uow.cycles.delete(cycle_id)
            uow.commit()
    except AcademicCycleInUseError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/cycles", response_model=List[AcademicCycleResponse], tags=["ciclos"],
    dependencies=[Depends(current_user)],
)
def list_cycles(
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> List[AcademicCycleResponse]:
    with uow:
        cycles = uow.cycles.list_all()
        if user.role != ROLE_ADMIN:
            allowed_ids = set(
                request.app.state.app_context.auth_service.cycle_ids_for_user(user)
            )
            cycles = [cycle for cycle in cycles if cycle.id in allowed_ids]
        counts = {cycle.id: uow.cycles.count_courses(cycle.id) for cycle in cycles}
    contexts = _cycle_contexts(request, cycles)
    return [
        _cycle_response(cycle, user, counts[cycle.id], contexts.get(cycle.id))
        for cycle in cycles
    ]


@app.get(
    "/student/courses",
    response_model=List[StudentCourseResponse],
    tags=["estudiantes"],
    dependencies=[Depends(current_user)],
)
def list_student_courses(
    request: Request, user: AuthenticatedUser = Depends(current_user)
) -> List[StudentCourseResponse]:
    if user.role != ROLE_STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Este recurso es exclusivo para estudiantes.")
    courses = request.app.state.app_context.auth_service.student_courses(user.id)
    return [StudentCourseResponse(**course) for course in courses]


@app.get(
    "/student/courses/{course_id}/weeks",
    response_model=StudentWeeksResponse,
    tags=["estudiantes"],
    dependencies=[Depends(current_user)],
)
def list_student_course_weeks(
    course_id: int,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
    session_service=Depends(get_session_service),
) -> StudentWeeksResponse:
    if user.role != ROLE_STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Este recurso es exclusivo para estudiantes.")
    if not request.app.state.app_context.auth_service.has_course_access(user, course_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No se encontró el curso matriculado.")
    with uow:
        course = uow.courses.get(course_id)
        cycle = uow.cycles.get(course.cycle_id) if course and course.cycle_id else None
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No se encontró el curso matriculado.")
    cycle_starts_on = cycle.starts_on if cycle else None
    sessions = session_service.list_sessions(course_id)
    grouped: list[list[SessionSummaryResponse]] = [[] for _ in range(16)]
    unassigned: list[SessionSummaryResponse] = []
    for item in sessions:
        session = SessionSummaryResponse(
            id=item.id,
            course_id=item.course_id,
            session_date=item.session_date,
            topic=item.topic,
            label=item.label,
            created_at=item.created_at,
        )
        if item.session_date is None or cycle_starts_on is None:
            unassigned.append(session)
            continue
        day_offset = (item.session_date - cycle_starts_on).days
        week_number = day_offset // 7 + 1
        if 1 <= week_number <= 16:
            grouped[week_number - 1].append(session)
        else:
            unassigned.append(session)
    return StudentWeeksResponse(
        course_id=course_id,
        cycle_starts_on=cycle_starts_on,
        weeks=(
            [
                StudentWeekResponse(week_number=index + 1, sessions=week_sessions)
                for index, week_sessions in enumerate(grouped)
            ]
            if cycle_starts_on is not None
            else []
        ),
        unassigned_sessions=unassigned,
    )


@app.get(
    "/student/history",
    response_model=List[StudentParticipationHistoryResponse],
    response_model_exclude_none=True,
    tags=["estudiantes"],
    dependencies=[Depends(current_user)],
)
def list_student_participation_history(
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> List[StudentParticipationHistoryResponse]:
    if user.role != ROLE_STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Este recurso es exclusivo para estudiantes.")
    history = request.app.state.app_context.auth_service.student_participation_history(
        user.id
    )
    return [StudentParticipationHistoryResponse(**entry) for entry in history]


@app.get(
    "/student/live-activity-history",
    response_model=List[StudentLiveActivityHistoryResponse],
    tags=["estudiantes"],
    dependencies=[Depends(current_user)],
)
def list_student_live_activity_history(
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> List[StudentLiveActivityHistoryResponse]:
    if user.role != ROLE_STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Este recurso es exclusivo para estudiantes.")
    history = _quick_service(request).student_live_activity_history(user.id)
    return [StudentLiveActivityHistoryResponse(**entry) for entry in history]


def _student_review_request_response(record) -> StudentReviewRequestResponse:
    return StudentReviewRequestResponse(
        id=record.id,
        participation_id=record.participation_id,
        evaluation_result_id=record.evaluation_result_id,
        course_id=record.course_id,
        course_name=record.course_name,
        student_name=record.student_name,
        student_username=record.student_username,
        reason=record.reason,
        status=record.status,
        target_name=record.target_name,
        target_score=record.target_score,
        resolution_comment=record.resolution_comment,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@app.get(
    "/student/evaluations",
    response_model=List[StudentEvaluationHistoryResponse],
    tags=["estudiantes"],
    dependencies=[Depends(current_user)],
)
def list_student_evaluations(
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> List[StudentEvaluationHistoryResponse]:
    if user.role != ROLE_STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Este recurso es exclusivo para estudiantes.")
    with uow:
        records = uow.evaluations.list_for_student(user.id)
    return [StudentEvaluationHistoryResponse(**record.__dict__) for record in records]


@app.get(
    "/courses/{course_id}/evaluations",
    response_model=List[StudentEvaluationResponse],
    tags=["evaluaciones"],
    dependencies=[Depends(require_course_access)],
)
def list_course_evaluations(
    course_id: int,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> List[StudentEvaluationResponse]:
    with uow:
        records = uow.evaluations.list_by_course(course_id)
    return [StudentEvaluationResponse(**record.__dict__) for record in records]


@app.post(
    "/courses/{course_id}/evaluations",
    response_model=StudentEvaluationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["evaluaciones"],
    dependencies=[Depends(require_course_access)],
)
def create_course_evaluation(
    course_id: int,
    payload: StudentEvaluationCreate,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> StudentEvaluationResponse:
    with uow:
        evaluation = uow.evaluations.create(course_id, payload.title)
        uow.commit()
    return StudentEvaluationResponse(**evaluation.__dict__)


@app.get(
    "/courses/{course_id}/evaluations/{evaluation_id}/students",
    response_model=List[EvaluationStudentResponse],
    tags=["evaluaciones"],
    dependencies=[Depends(require_course_access)],
)
def list_evaluation_students(
    course_id: int,
    evaluation_id: int,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> List[EvaluationStudentResponse]:
    with uow:
        records = uow.evaluations.list_students(course_id, evaluation_id)
        if records is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No se encontró la evaluación.")
    return [EvaluationStudentResponse(**record.__dict__) for record in records]


@app.patch(
    "/courses/{course_id}/evaluations/{evaluation_id}/students/{student_id}",
    response_model=EvaluationStudentResponse,
    tags=["evaluaciones"],
    dependencies=[Depends(require_course_access)],
)
def update_evaluation_student_result(
    course_id: int,
    evaluation_id: int,
    student_id: int,
    payload: EvaluationStudentResultUpdate,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> EvaluationStudentResponse:
    with uow:
        record = uow.evaluations.save_student_result(
            course_id,
            evaluation_id,
            student_id,
            payload.score,
            payload.feedback,
            payload.grade_visible,
        )
        if record is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No se encontró el alumno o evaluación.")
        uow.commit()
    return EvaluationStudentResponse(**record.__dict__)


@app.post(
    "/student/review-requests",
    response_model=StudentReviewRequestResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["estudiantes"],
    dependencies=[Depends(current_user)],
)
def create_student_review_request(
    payload: StudentReviewRequestCreate,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> StudentReviewRequestResponse:
    if user.role != ROLE_STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Este recurso es exclusivo para estudiantes.")
    with uow:
        # SEG-02 (H-028): una sola solicitud abierta por nota.
        had_open = uow.review_requests.has_open_request(
            user.id, payload.participation_id, payload.evaluation_result_id
        )
        review_request = uow.review_requests.create_for_visible_target(
            user.id,
            payload.participation_id,
            payload.evaluation_result_id,
            payload.reason,
        )
        if review_request is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                "No se encontró una participación propia con nota visible.",
            )
        if had_open:
            # Se sale sin confirmar: la solicitud duplicada no se guarda.
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Ya tienes una solicitud de revisión abierta para esta nota.",
            )
        uow.commit()
    return _student_review_request_response(review_request)


@app.get(
    "/student/review-requests",
    response_model=List[StudentReviewRequestResponse],
    tags=["estudiantes"],
    dependencies=[Depends(current_user)],
)
def list_student_review_requests(
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> List[StudentReviewRequestResponse]:
    if user.role != ROLE_STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Este recurso es exclusivo para estudiantes.")
    with uow:
        records = uow.review_requests.list_for_student(user.id)
    return [_student_review_request_response(record) for record in records]


@app.get(
    "/courses/{course_id}/review-requests",
    response_model=List[StudentReviewRequestResponse],
    tags=["participación"],
    dependencies=[Depends(require_course_access)],
)
def list_course_review_requests(
    course_id: int,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> List[StudentReviewRequestResponse]:
    with uow:
        records = uow.review_requests.list_by_course(course_id)
    return [_student_review_request_response(record) for record in records]


@app.patch(
    "/courses/{course_id}/review-requests/{request_id}",
    response_model=StudentReviewRequestResponse,
    tags=["participación"],
    dependencies=[Depends(require_course_access)],
)
def update_course_review_request_status(
    course_id: int,
    request_id: int,
    payload: StudentReviewRequestStatusUpdate,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> StudentReviewRequestResponse:
    with uow:
        record = uow.review_requests.update_resolution(
            course_id,
            request_id,
            payload.status,
            payload.resolution_comment,
            payload.revised_score,
        )
        if record is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                "No se encontró la solicitud de revisión en el curso indicado.",
            )
        uow.commit()
    return _student_review_request_response(record)


@app.get(
    "/admin/teachers",
    response_model=List[TeacherAssignmentResponse],
    tags=["administración"],
    dependencies=[Depends(require_admin)],
)
def list_teachers(request: Request) -> List[TeacherAssignmentResponse]:
    teachers = request.app.state.app_context.auth_service.teachers()
    return [TeacherAssignmentResponse(**teacher) for teacher in teachers]


@app.get(
    "/admin/students",
    response_model=List[StudentAccountResponse],
    tags=["administración"],
    dependencies=[Depends(require_admin)],
)
def list_student_accounts(request: Request) -> List[StudentAccountResponse]:
    accounts = request.app.state.app_context.auth_service.students()
    return [StudentAccountResponse(**account) for account in accounts]


@app.post(
    "/admin/students",
    response_model=StudentAccountCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["administración"],
    dependencies=[Depends(require_admin)],
)
def create_student_account(
    payload: StudentAccountCreateRequest, request: Request
) -> StudentAccountCreatedResponse:
    try:
        account, temporary_password = request.app.state.app_context.auth_service.create_student(
            payload.username, payload.full_name, payload.email
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return StudentAccountCreatedResponse(**account, temporary_password=temporary_password)


@app.post(
    "/admin/students/{student_id}/reset-password",
    response_model=TemporaryPasswordResponse,
    tags=["administración"],
    dependencies=[Depends(require_admin)],
)
def reset_student_account_password(student_id: int, request: Request) -> TemporaryPasswordResponse:
    try:
        temporary_password = request.app.state.app_context.auth_service.reset_student_password(
            student_id
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    audit("restablecimiento_clave", cuenta_id=student_id, rol_cuenta="estudiante", usuario_id=_actor_id(request))
    return TemporaryPasswordResponse(temporary_password=temporary_password)


@app.post(
    "/admin/teachers",
    response_model=TeacherCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["administración"],
    dependencies=[Depends(require_admin)],
)
def create_teacher(
    payload: TeacherCreateRequest, request: Request
) -> TeacherCreatedResponse:
    try:
        teacher, temporary_password = request.app.state.app_context.auth_service.create_teacher(
            username=payload.username,
            full_name=payload.full_name,
            dni=payload.dni,
            email=payload.email,
            phone_number=payload.phone_number,
            course_ids=payload.course_ids,
            last_names=payload.last_names,
            first_names=payload.first_names,
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    audit("alta_docente", cuenta_id=teacher["id"], usuario_id=_actor_id(request))
    return TeacherCreatedResponse(**teacher, temporary_password=temporary_password)


@app.put(
    "/admin/teachers/{teacher_id}",
    response_model=TeacherAssignmentResponse,
    tags=["administración"],
    dependencies=[Depends(require_admin)],
)
def update_teacher(
    teacher_id: int, payload: TeacherUpdateRequest, request: Request
) -> TeacherAssignmentResponse:
    try:
        teacher = request.app.state.app_context.auth_service.update_teacher(
            teacher_id=teacher_id,
            username=payload.username,
            full_name=payload.full_name,
            dni=payload.dni,
            email=payload.email,
            phone_number=payload.phone_number,
            last_names=payload.last_names,
            first_names=payload.first_names,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return TeacherAssignmentResponse(**teacher)


@app.patch(
    "/admin/teachers/{teacher_id}/status",
    response_model=TeacherAssignmentResponse,
    tags=["administración"],
    dependencies=[Depends(require_admin)],
)
def set_teacher_status(
    teacher_id: int, payload: TeacherActiveRequest, request: Request
) -> TeacherAssignmentResponse:
    try:
        teacher = request.app.state.app_context.auth_service.set_teacher_active(
            teacher_id, payload.active
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    audit("estado_docente", cuenta_id=teacher_id, activo=payload.active, usuario_id=_actor_id(request))
    return TeacherAssignmentResponse(**teacher)


@app.post(
    "/admin/teachers/{teacher_id}/reset-password",
    response_model=TemporaryPasswordResponse,
    tags=["administración"],
    dependencies=[Depends(require_admin)],
)
def reset_teacher_password(teacher_id: int, request: Request) -> TemporaryPasswordResponse:
    try:
        temporary_password = request.app.state.app_context.auth_service.reset_teacher_password(
            teacher_id
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    audit("restablecimiento_clave", cuenta_id=teacher_id, rol_cuenta="docente", usuario_id=_actor_id(request))
    return TemporaryPasswordResponse(temporary_password=temporary_password)


@app.put(
    "/admin/teachers/{teacher_id}/courses",
    response_model=TeacherAssignmentResponse,
    tags=["administración"],
    dependencies=[Depends(require_admin)],
)
def assign_teacher_courses(
    teacher_id: int,
    payload: TeacherCourseAssignmentRequest,
    request: Request,
) -> TeacherAssignmentResponse:
    auth_service = request.app.state.app_context.auth_service
    try:
        updated = auth_service.assign_courses(teacher_id, payload.course_ids)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    if not updated:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Docente {teacher_id} no encontrado.")
    teacher = next(
        (item for item in auth_service.teachers() if item["id"] == teacher_id), None
    )
    if teacher is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Docente {teacher_id} no encontrado.")
    audit("asignacion_cursos", cuenta_id=teacher_id, cursos=",".join(map(str, payload.course_ids)), usuario_id=_actor_id(request))
    return TeacherAssignmentResponse(**teacher)


@app.post(
    "/courses", response_model=CourseResponse, status_code=status.HTTP_201_CREATED, tags=["cursos"],
)
def create_course(
    payload: CourseCreateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> CourseResponse:
    """HU-C4: registra un curso (código, nombre) dentro de un ciclo.

    El Administrador puede crear cursos en cualquier ciclo. El docente los
    crea dentro de sus propios ciclos y el curso queda asignado a él.
    """
    if user.role == ROLE_STUDENT or (user.role == ROLE_TEACHER and payload.cycle_id is None):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Los cursos se registran dentro de uno de tus ciclos académicos.",
        )
    try:
        with uow:
            if payload.cycle_id is not None:
                target_cycle = uow.cycles.get(payload.cycle_id)
                if target_cycle is None:
                    raise HTTPException(
                        status.HTTP_404_NOT_FOUND, f"Ciclo {payload.cycle_id} no encontrado."
                    )
                if user.role == ROLE_TEACHER and target_cycle.owner_teacher_id != user.id:
                    raise HTTPException(
                        status.HTTP_403_FORBIDDEN,
                        "Solo puedes registrar cursos en los ciclos que creaste.",
                    )
                if not target_cycle.enabled:
                    raise HTTPException(
                        status.HTTP_409_CONFLICT,
                        f"El ciclo “{target_cycle.name}” está deshabilitado y no admite cursos nuevos.",
                    )
            course = uow.courses.create(payload.name, cycle_id=payload.cycle_id, code=payload.code)
            uow.commit()
    except DuplicateCourseCodeError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    if user.role == ROLE_TEACHER:
        request.app.state.app_context.auth_service.add_course_assignment(user.id, course.id)
    return _course_response(course)


def _require_course_editor(request: Request, course_id: int, user: AuthenticatedUser) -> None:
    """HU-C4: el docente modifica los cursos que tiene asignados; el
    Administrador, cualquiera."""
    if user.role == ROLE_STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No puedes modificar cursos.")
    if not request.app.state.app_context.auth_service.has_course_access(user, course_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes acceso a este curso.")


@app.patch(
    "/courses/{course_id}", response_model=CourseResponse, tags=["cursos"],
)
def update_course(
    course_id: int,
    payload: CourseUpdateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> CourseResponse:
    """HU-C4: modifica código, nombre o estado. Deshabilitar da de baja el
    curso sin borrarlo: se conserva su histórico, pero no admite sesiones ni
    actividades nuevas."""
    _require_course_editor(request, course_id, user)
    sent = payload.model_fields_set
    if "name" in sent and payload.name is None:
        raise HTTPException(422, "El nombre no puede quedar vacío.")
    try:
        with uow:
            course = uow.courses.update(
                course_id,
                name=payload.name,
                code=payload.code,
                enabled=payload.enabled,
                clear_code="code" in sent and payload.code is None,
            )
            if course is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, f"Curso {course_id} no encontrado.")
            uow.commit()
    except DuplicateCourseCodeError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _course_response(course)


@app.delete(
    "/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["cursos"],
)
def delete_course(
    course_id: int,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> Response:
    """HU-C4: la eliminación definitiva solo procede si el curso no tiene
    datos asociados (matrícula, sesiones, participaciones, evaluaciones...)."""
    _require_course_editor(request, course_id, user)
    try:
        with uow:
            if not uow.courses.delete(course_id):
                raise HTTPException(status.HTTP_404_NOT_FOUND, f"Curso {course_id} no encontrado.")
            uow.commit()
    except CourseInUseError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/courses", response_model=List[CourseResponse], tags=["cursos"],
    dependencies=[Depends(current_user)],
)
def list_courses(
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> List[CourseResponse]:
    """Todos los cursos (HU-S1: el docente elige el curso de la sesión)."""
    if user.role == ROLE_STUDENT:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Consulta los cursos y sesiones desde el portal de estudiante.",
        )
    with uow:
        courses = uow.courses.list_all()
    allowed_ids = set(request.app.state.app_context.auth_service.course_ids_for_user(user))
    courses = [course for course in courses if course.id in allowed_ids]
    return [_course_response(course) for course in courses]


@app.get(
    "/courses/{course_id}", response_model=CourseResponse, tags=["cursos"],
    dependencies=[Depends(require_course_access)],
)
def get_course(course_id: int, uow: UnitOfWork = Depends(new_unit_of_work)) -> CourseResponse:
    with uow:
        course = uow.courses.get(course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Curso {course_id} no encontrado.")
    return _course_response(course)


# --------------------------------------------------------------------------
# Material académico (HU-M1)
# --------------------------------------------------------------------------


def _course_material_response(material) -> CourseMaterialResponse:
    return CourseMaterialResponse(
        id=material.id,
        course_id=material.course_id,
        class_session_id=material.class_session_id,
        file_name=material.file_name,
        title=material.title,
        topic=material.topic,
        content_type=material.content_type,
        size_bytes=material.size_bytes,
        created_at=material.created_at,
        updated_at=material.updated_at,
    )


@app.get(
    "/courses/{course_id}/materials",
    response_model=List[CourseMaterialResponse],
    tags=["material académico"],
    dependencies=[Depends(require_course_access)],
)
def list_course_materials(
    course_id: int,
    material_service: CourseMaterialService = Depends(get_material_service),
) -> List[CourseMaterialResponse]:
    try:
        return [
            _course_material_response(material)
            for material in material_service.list_for_course(course_id)
        ]
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@app.post(
    "/courses/{course_id}/materials",
    response_model=CourseMaterialResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["material académico"],
    dependencies=[Depends(require_course_access)],
)
def upload_course_material(
    course_id: int,
    file: UploadFile = File(...),
    title: Optional[str] = Form(None, max_length=255),
    topic: Optional[str] = Form(None, max_length=255),
    class_session_id: Optional[int] = Form(None, gt=0),
    material_service: CourseMaterialService = Depends(get_material_service),
) -> CourseMaterialResponse:
    file_data = file.file.read(MAX_MATERIAL_FILE_BYTES + 1)
    try:
        material = material_service.upload(
            course_id=course_id,
            file_name=file.filename or "",
            file_data=file_data,
            title=title,
            topic=topic,
            class_session_id=class_session_id,
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except SessionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except MaterialQuotaExceededError as exc:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, str(exc)) from exc
    except MaterialFormatError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _course_material_response(material)


@app.get(
    "/courses/{course_id}/materials/{material_id}/content",
    tags=["material académico"],
    dependencies=[Depends(require_course_access)],
)
def download_course_material(
    course_id: int,
    material_id: int,
    material_service: CourseMaterialService = Depends(get_material_service),
) -> Response:
    try:
        content = material_service.get_content(course_id, material_id)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except CourseMaterialNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    response = Response(
        content=content.file_data,
        media_type=content.content_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(content.file_name)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
    return response


@app.get(
    "/courses/{course_id}/materials/{material_id}/text",
    response_class=PlainTextResponse,
    tags=["material académico"],
    dependencies=[Depends(require_course_access)],
)
def read_course_material_text(
    course_id: int,
    material_id: int,
    material_service: CourseMaterialService = Depends(get_material_service),
) -> PlainTextResponse:
    try:
        content = material_service.get_content(course_id, material_id)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except CourseMaterialNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return PlainTextResponse(content.extracted_text, headers={"Cache-Control": "no-store"})


@app.put(
    "/courses/{course_id}/materials/{material_id}",
    response_model=CourseMaterialResponse,
    tags=["material académico"],
    dependencies=[Depends(require_course_access)],
)
def replace_course_material(
    course_id: int,
    material_id: int,
    file: UploadFile = File(...),
    material_service: CourseMaterialService = Depends(get_material_service),
) -> CourseMaterialResponse:
    file_data = file.file.read(MAX_MATERIAL_FILE_BYTES + 1)
    try:
        material = material_service.replace_file(
            course_id, material_id, file.filename or "", file_data
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except CourseMaterialNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except MaterialQuotaExceededError as exc:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, str(exc)) from exc
    except MaterialFormatError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _course_material_response(material)


@app.delete(
    "/courses/{course_id}/materials/{material_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["material académico"],
    dependencies=[Depends(require_course_access)],
)
def delete_course_material(
    course_id: int,
    material_id: int,
    material_service: CourseMaterialService = Depends(get_material_service),
) -> None:
    try:
        material_service.delete(course_id, material_id)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except CourseMaterialNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


# --------------------------------------------------------------------------
# Estudiantes
# --------------------------------------------------------------------------


@app.post(
    "/courses/{course_id}/students",
    response_model=StudentEnrollmentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["estudiantes"],
    dependencies=[Depends(require_course_access)],
)
def enroll_student(
    course_id: int,
    payload: StudentEnrollRequest,
    request: Request,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> StudentEnrollmentResponse:
    """Matricula un estudiante en el curso (idempotente por `external_ref`).

    Es el equivalente en producción a `Student(student_id=i, ...)` en la
    simulación: la diferencia es que aquí crea también la fila de
    `student_state` en `Beta(alpha_init, beta_init)` de forma persistente,
    en vez de un objeto que muere al terminar la corrida.
    """
    try:
        return _enroll_student(course_id, payload, uow, request)
    except IntegrityError:
        # REN-06 (H-033): otra petición idéntica registró la matrícula en el
        # mismo instante; la restricción única ya evitó el duplicado.
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "La matrícula ya fue registrada por otra operación simultánea. Actualiza la lista.",
        ) from None


def _enroll_student(course_id: int, payload: StudentEnrollRequest, uow: UnitOfWork, request: Request):
    with uow:
        normalized_email = payload.email.strip().lower() if payload.email else None
        username_account = uow.student_accounts.get_by_username(payload.external_ref)
        email_account = (
            uow.student_accounts.get_by_email(normalized_email)
            if normalized_email
            else None
        )
        if (
            username_account is not None
            and email_account is not None
            and username_account.id != email_account.id
        ):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "El código y el correo ya pertenecen a cuentas diferentes.",
            )
        account = email_account or username_account
        if account is not None and account.role != ROLE_STUDENT:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "El código o correo ya pertenece a una cuenta que no es de estudiante.",
            )
        if account is not None and not account.active:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "La cuenta de estudiante asociada está inactiva.",
            )
        if (
            account is not None
            and account.email
            and normalized_email
            and account.email.strip().lower() != normalized_email
        ):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "El código ya pertenece a una cuenta asociada a otro correo.",
            )
        temporary_password = None
        if account is None:
            temporary_password, temp_expires = new_initial_password(payload.external_ref)
            account = uow.student_accounts.create_student(
                username=payload.external_ref,
                full_name=payload.display_name,
                email=normalized_email,
                password_hash=hash_temporary_password(temporary_password),
                temp_password_expires_at=temp_expires,
            )
        elif account.username != payload.external_ref:
            # H-005: nunca se cambia el usuario de una cuenta que tiene
            # matrículas en otros cursos (antes bastaba conocer su correo).
            # La matrícula se vincula a la cuenta existente, pero el usuario
            # con el que esa persona inicia sesión no cambia.
            if not uow.student_accounts.has_enrollments_outside_course(account.id, course_id):
                account = uow.student_accounts.update_username(account.id, payload.external_ref)
        student = uow.students.get_or_create(
            course_id=course_id,
            external_ref=payload.external_ref,
            display_name=payload.display_name,
            alpha_init=payload.alpha_init,
            beta_init=payload.beta_init,
            phone_number=payload.phone_number,
            email=normalized_email,
            user_id=account.id,
        )
        uow.commit()
    audit("matricula", curso_id=course_id, estudiante_id=student.id, cuenta_id=account.id,
          cuenta_nueva=temporary_password is not None, usuario_id=_actor_id(request))
    return StudentEnrollmentResponse(
        **_student_response(student).model_dump(),
        account_username=account.username,
        temporary_password=temporary_password,
    )


@app.post(
    "/courses/{course_id}/students/import",
    response_model=RosterImportResponse,
    tags=["estudiantes"],
    dependencies=[Depends(require_course_access)],
)
def import_students_from_excel(
    course_id: int,
    response: Response,
    file: UploadFile = File(..., description="Excel .xlsx con columnas de código y nombre."),
    roster_service=Depends(get_roster_service),
) -> RosterImportResponse:
    """HU-C1: carga la lista de estudiantes desde un Excel.

    Encabezados aceptados: `codigo` (o matrícula) y `nombre` (o apellidos y
    nombres). Las filas válidas se guardan; las inválidas se devuelven en
    `errors` con su número de fila. Si el archivo no tiene la estructura
    esperada, responde 400 y no se guarda nada. Para cursos asociados a un
    ciclo, solo se permite una carga con filas válidas; los cursos históricos
    sin ciclo conservan su comportamiento idempotente.
    """
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El archivo debe ser un Excel en formato .xlsx.")
    data = file.file.read(MAX_FILE_BYTES + 1)  # endpoint síncrono: corre en el threadpool
    try:
        result = roster_service.import_roster(course_id, data)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except RosterFormatError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except RosterAlreadyImportedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    response.headers["Cache-Control"] = "no-store"
    return RosterImportResponse(
        total_rows=result.total_rows,
        created=result.created,
        updated=result.updated,
        unchanged=result.unchanged,
        errors=[RosterRowErrorResponse(row=e.row_number, message=e.message) for e in result.errors],
        warnings=[
            RosterRowErrorResponse(row=warning.row_number, message=warning.message)
            for warning in result.warnings
        ],
        created_accounts=result.created_accounts,
        updated_accounts=result.updated_accounts,
    )


@app.get(
    "/courses/{course_id}/students", response_model=List[StudentResponse], tags=["estudiantes"],
    dependencies=[Depends(require_course_access)],
)
def list_students(
    course_id: int, include_inactive: bool = False, uow: UnitOfWork = Depends(new_unit_of_work)
) -> List[StudentResponse]:
    """Lista del curso. Por defecto solo estudiantes activos; con
    `include_inactive=true` también los retirados."""
    with uow:
        students = uow.students.list_by_course(course_id, include_inactive=include_inactive)
    return [_student_response(s) for s in students]


@app.patch(
    "/students/{student_id}", response_model=StudentResponse, tags=["estudiantes"],
    dependencies=[Depends(require_student_access)],
)
def update_student(
    student_id: int,
    payload: StudentUpdateRequest,
    request: Request,
    roster_service=Depends(get_roster_service),
) -> StudentResponse:
    """HU-C1: corrige nombre/código, retira (`active=false`) o reincorpora a un estudiante."""
    try:
        student = roster_service.update_student(
            student_id,
            external_ref=payload.external_ref,
            display_name=payload.display_name,
            active=payload.active,
            phone_number=payload.phone_number,
            email=payload.email,
        )
    except StudentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except DuplicateStudentError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    request.app.state.app_context.quick_activity_service.forget_student(student_id)
    return _student_response(student)


@app.post(
    "/students/{student_id}/reset-password",
    response_model=TemporaryPasswordResponse,
    tags=["estudiantes"],
    dependencies=[Depends(require_student_access)],
)
def reset_student_password(
    student_id: int,
    request: Request,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> TemporaryPasswordResponse:
    user: AuthenticatedUser = request.state.authenticated_user
    if user.role not in {ROLE_ADMIN, ROLE_TEACHER}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo un docente o administrador puede restablecer la contraseña.")
    with uow:
        student = uow.students.get(student_id)
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Estudiante {student_id} no encontrado.")
    if student.user_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este estudiante aún no tiene una cuenta asociada.")
    auth_service = request.app.state.app_context.auth_service
    if user.role == ROLE_TEACHER:
        # H-005: la clave es de la CUENTA, compartida entre cursos. Un docente
        # solo la restablece si todas las matrículas activas son de sus cursos.
        account_courses = auth_service.student_account_course_ids(student.user_id)
        if not account_courses <= set(auth_service.course_ids_for_user(user)):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Este estudiante también está matriculado en cursos de otros docentes. "
                "El restablecimiento de su contraseña corresponde al Administrador.",
            )
    try:
        temporary_password = request.app.state.app_context.auth_service.reset_student_password(
            student.user_id
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    audit("restablecimiento_clave", cuenta_id=student.user_id, rol_cuenta="estudiante", usuario_id=user.id)
    return TemporaryPasswordResponse(temporary_password=temporary_password)


@app.get(
    "/students/{student_id}/state", response_model=StudentStateResponse, tags=["estudiantes"],
    dependencies=[Depends(require_student_access)],
)
def get_student_state(student_id: int, uow: UnitOfWork = Depends(new_unit_of_work)) -> StudentStateResponse:
    with uow:
        candidates = uow.student_states.get_candidates_readonly([student_id])
    if not candidates:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Estudiante {student_id} no encontrado.")
    c = candidates[0]
    return StudentStateResponse(
        student_id=c.student_id,
        alpha=c.alpha,
        beta=c.beta,
        n_present=c.n_present,
        n_selected=c.n_selected,
        estimated_need_probability=c.alpha / (c.alpha + c.beta),
    )


@app.get(
    "/students/{student_id}/history",
    response_model=List[SelectionEventResponse],
    tags=["estudiantes"],
    dependencies=[Depends(require_student_access)],
)
def get_student_history(
    student_id: int, limit: int = Query(50, ge=1, le=1000), uow: UnitOfWork = Depends(new_unit_of_work)
) -> List[SelectionEventResponse]:
    """Historial de eventos de selección del estudiante, más reciente
    primero -- la traza de auditoría que responde "¿por qué fue/no fue
    elegido este estudiante, y cuándo?".
    """
    with uow:
        events = uow.events.history_for_student(student_id, limit=limit)
    return [
        SelectionEventResponse(
            id=e.id, decision_run_id=e.decision_run_id, student_id=e.student_id,
            present=e.present, selected=e.selected, alpha_before=e.alpha_before,
            beta_before=e.beta_before, alpha_after=e.alpha_after, beta_after=e.beta_after,
            created_at=e.created_at,
        )
        for e in events
    ]


# --------------------------------------------------------------------------
# Sesiones de clase y asistencia (HU-S1, HU-S2)
# --------------------------------------------------------------------------


@app.post(
    "/courses/{course_id}/syllabus",
    response_model=SyllabusEntryResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["sesiones"],
    dependencies=[Depends(require_course_access)],
)
def set_syllabus_entry(
    course_id: int, payload: SyllabusEntryRequest, session_service=Depends(get_session_service)
) -> SyllabusEntryResponse:
    """Registra (o reemplaza) el tema previsto para una fecha. Es lo que
    el sistema propone al iniciar una sesión ese día."""
    try:
        entry = session_service.set_syllabus_entry(course_id, payload.session_date, payload.topic)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return SyllabusEntryResponse(
        id=entry.id, course_id=entry.course_id, session_date=entry.session_date, topic=entry.topic
    )


@app.get(
    "/courses/{course_id}/syllabus", response_model=List[SyllabusEntryResponse], tags=["sesiones"],
    dependencies=[Depends(require_course_access)],
)
def list_syllabus(
    course_id: int, session_service=Depends(get_session_service)
) -> List[SyllabusEntryResponse]:
    try:
        entries = session_service.list_syllabus(course_id)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return [
        SyllabusEntryResponse(id=e.id, course_id=e.course_id, session_date=e.session_date, topic=e.topic)
        for e in entries
    ]


@app.get(
    "/courses/{course_id}/class-sessions/proposal",
    response_model=SessionProposalResponse,
    tags=["sesiones"],
    dependencies=[Depends(require_course_access)],
)
def propose_session(
    course_id: int,
    session_date: Optional[date] = None,
    session_service=Depends(get_session_service),
) -> SessionProposalResponse:
    """HU-S1: fecha (hoy por defecto) y tema propuesto (del sílabo, si existe)
    para mostrar al docente ANTES de iniciar la sesión."""
    try:
        proposal = session_service.propose(course_id, session_date)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return SessionProposalResponse(
        session_date=proposal.session_date, suggested_topic=proposal.suggested_topic
    )


@app.get(
    "/courses/{course_id}/exposure-time-settings",
    response_model=ExposureTimeSettingsResponse,
    tags=["sesiones"],
    dependencies=[Depends(require_course_access)],
)
def get_exposure_time_settings(
    course_id: int,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> ExposureTimeSettingsResponse:
    with uow:
        if uow.courses.get(course_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Curso {course_id} no encontrado.")
        settings = uow.exposure_time_settings.get_or_create(course_id)
        uow.commit()
    return ExposureTimeSettingsResponse(
        course_id=settings.course_id,
        min_minutes=settings.min_minutes,
        max_minutes=settings.max_minutes,
        min_score=settings.min_score,
        max_score=settings.max_score,
        updated_at=settings.updated_at,
    )


@app.put(
    "/courses/{course_id}/exposure-time-settings",
    response_model=ExposureTimeSettingsResponse,
    tags=["sesiones"],
    dependencies=[Depends(require_course_access)],
)
def update_exposure_time_settings(
    course_id: int,
    payload: ExposureTimeSettingsRequest,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> ExposureTimeSettingsResponse:
    with uow:
        if uow.courses.get(course_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Curso {course_id} no encontrado.")
        settings = uow.exposure_time_settings.update(
            course_id,
            payload.min_minutes,
            payload.max_minutes,
            payload.min_score,
            payload.max_score,
        )
        uow.commit()
    return ExposureTimeSettingsResponse(
        course_id=settings.course_id,
        min_minutes=settings.min_minutes,
        max_minutes=settings.max_minutes,
        min_score=settings.min_score,
        max_score=settings.max_score,
        updated_at=settings.updated_at,
    )


@app.post(
    "/courses/{course_id}/class-sessions",
    response_model=SessionDetailResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["sesiones"],
    dependencies=[Depends(require_course_access)],
)
def start_class_session(
    course_id: int, payload: SessionStartRequest, session_service=Depends(get_session_service)
) -> SessionDetailResponse:
    """HU-S1: inicia una sesión de clase con el tema confirmado/corregido
    por el docente y deja registrada la asistencia inicial (por defecto,
    todos los estudiantes activos presentes)."""
    try:
        detail = session_service.start_session(
            course_id,
            topic=payload.topic,
            session_date=payload.session_date,
            present_student_ids=payload.present_student_ids,
            label=payload.label,
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except CourseDisabledError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except (InvalidAttendanceError, ValueError) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _session_detail_response(detail)


@app.get(
    "/courses/{course_id}/class-sessions",
    response_model=List[SessionSummaryResponse],
    tags=["sesiones"],
    dependencies=[Depends(require_course_access)],
)
def list_class_sessions(
    course_id: int, session_service=Depends(get_session_service)
) -> List[SessionSummaryResponse]:
    try:
        sessions = session_service.list_sessions(course_id)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return [
        SessionSummaryResponse(
            id=x.id, course_id=x.course_id, session_date=x.session_date,
            topic=x.topic, label=x.label, created_at=x.created_at,
        )
        for x in sessions
    ]


@app.get(
    "/class-sessions/{class_session_id}", response_model=SessionDetailResponse, tags=["sesiones"],
    dependencies=[Depends(require_class_session_access)],
)
def get_class_session(
    class_session_id: int, session_service=Depends(get_session_service)
) -> SessionDetailResponse:
    try:
        detail = session_service.get_session(class_session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return _session_detail_response(detail)


@app.put(
    "/class-sessions/{class_session_id}/attendance",
    response_model=SessionDetailResponse,
    tags=["sesiones"],
    dependencies=[Depends(require_class_session_access)],
)
def update_attendance(
    class_session_id: int,
    payload: AttendanceUpdateRequest,
    session_service=Depends(get_session_service),
) -> SessionDetailResponse:
    """HU-S2: marca o desmarca la asistencia de uno o varios estudiantes.
    La selección posterior (`present_student_ids` omitido) usa esta marca."""
    try:
        detail = session_service.set_attendance(
            class_session_id, {m.student_id: m.present for m in payload.attendance}
        )
    except SessionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidAttendanceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _session_detail_response(detail)


# --------------------------------------------------------------------------
# Selección (el caso de uso central)
# --------------------------------------------------------------------------


@app.post(
    "/courses/{course_id}/sessions/select",
    response_model=DecisionResultResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["selección"],
    dependencies=[Depends(require_course_access)],
)
def run_selection(
    course_id: int,
    payload: RunSelectionRequest,
    selection_service=Depends(get_selection_service),
) -> DecisionResultResponse:
    """Ejecuta una selección real y la persiste de forma atómica.

    Este es EL endpoint que reemplaza al bucle `for class_idx in
    range(n_classes)` de la simulación: cada llamada es una "clase" o
    "evento de selección" real, hecha por un cliente externo, en
    cualquier momento, potencialmente al mismo tiempo que otras llamadas
    para otros cursos (o incluso el mismo curso, aunque eso dispararía el
    control de concurrencia descrito en el README).
    """
    try:
        result = selection_service.run_selection(
            course_id=course_id,
            present_student_ids=payload.present_student_ids,
            k=payload.k,
            method_name=payload.method,
            method_params=payload.method_params,
            class_session_id=payload.class_session_id,
            session_label=payload.session_label,
            request_id=payload.request_id,
        )
    except UnknownSelectorError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except InvalidSelectorParametersError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except InvalidSelectionStudentsError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except NoEligibleStudentsError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except NoClassSessionError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except (ValueError, TypeError) as exc:
        # SEG-09 (H-020): hiperparámetros inválidos de la estrategia (p. ej. tau <= 0).
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Parámetros de selección no válidos: {exc}") from exc

    return DecisionResultResponse(
        decision_run_id=result.decision_run_id,
        class_session_id=result.class_session_id,
        method_name=result.method_name,
        considered_student_ids=result.considered_student_ids,
        selected_student_ids=result.selected_student_ids,
        created_at=result.created_at,
        request_id=result.request_id,
    )


@app.post(
    "/courses/{course_id}/decision-runs/{decision_run_id}/participations",
    response_model=List[ParticipationResponse],
    status_code=status.HTTP_201_CREATED,
    tags=["participación"],
    dependencies=[Depends(require_course_access)],
)
def record_participations(
    course_id: int,
    decision_run_id: int,
    payload: ParticipationBatchRequest,
    request: Request,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> List[ParticipationResponse]:
    """Registra la nota y asistencia de los estudiantes seleccionados."""
    student_ids = [item.student_id for item in payload.participations]
    if len(student_ids) != len(set(student_ids)):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "No repitas un estudiante en el mismo registro de participación.",
        )
    try:
        records = None
        for attempt in (1, 2):
            # REN-06 (H-033): si dos registros simultáneos chocan en la
            # restricción única, el segundo intento actualiza las filas ya creadas.
            try:
                records = _record_participations(uow, course_id, decision_run_id, payload)
                break
            except IntegrityError:
                if attempt == 2:
                    raise HTTPException(
                        status.HTTP_409_CONFLICT,
                        "Otra operación registró estas notas al mismo tiempo. Vuelve a intentarlo.",
                    ) from None
                uow = request.app.state.app_context.uow_factory()
    except ParticipationDecisionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidParticipationStudentError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return [ParticipationResponse(**record.__dict__) for record in records]


def _record_participations(uow: UnitOfWork, course_id: int, decision_run_id: int, payload):
    if True:
        with uow:
            records = uow.participations.record_many(
                course_id,
                decision_run_id,
                {
                    item.student_id: (item.score, item.present)
                    for item in payload.participations
                },
                {
                    item.student_id: (
                        (item.question or "").strip() or None,
                        (item.comment or "").strip() or None,
                        item.difficulty,
                        item.grade_visible,
                    )
                    for item in payload.participations
                },
            )
            uow.commit()
    return records


@app.get(
    "/courses/{course_id}/participations",
    response_model=List[ParticipationResponse],
    tags=["participación"],
    dependencies=[Depends(require_course_access)],
)
def list_course_participations(
    course_id: int,
    limit: int = 200,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> List[ParticipationResponse]:
    """Historial de notas y asistencia del curso, más reciente primero."""
    if not 1 <= limit <= 1000:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "El límite debe estar entre 1 y 1000."
        )
    with uow:
        records = uow.participations.list_by_course(course_id, limit=limit)
    return [ParticipationResponse(**record.__dict__) for record in records]


@app.patch(
    "/courses/{course_id}/participations/{participation_id}/visibility",
    response_model=ParticipationResponse,
    tags=["participación"],
    dependencies=[Depends(require_course_access)],
)
def update_participation_grade_visibility(
    course_id: int,
    participation_id: int,
    payload: ParticipationGradeVisibilityRequest,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> ParticipationResponse:
    with uow:
        record = uow.participations.set_grade_visibility(
            course_id, participation_id, payload.grade_visible
        )
        if record is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                "No se encontró la participación en el curso indicado.",
            )
        uow.commit()
    return ParticipationResponse(**record.__dict__)


@app.patch(
    "/courses/{course_id}/participations/{participation_id}/comment",
    response_model=ParticipationResponse,
    tags=["participación"],
    dependencies=[Depends(require_course_access)],
)
def update_participation_comment(
    course_id: int,
    participation_id: int,
    payload: ParticipationCommentRequest,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> ParticipationResponse:
    with uow:
        record = uow.participations.set_comment(
            course_id, participation_id, (payload.comment or "").strip() or None
        )
        if record is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                "No se encontró la participación en el curso indicado.",
            )
        uow.commit()
    return ParticipationResponse(**record.__dict__)


@app.patch(
    "/courses/{course_id}/participations/{participation_id}/void",
    response_model=ParticipationResponse,
    tags=["participación"],
    dependencies=[Depends(require_course_access)],
)
def update_participation_void_status(
    course_id: int,
    participation_id: int,
    payload: ParticipationVoidedRequest,
    uow: UnitOfWork = Depends(new_unit_of_work),
) -> ParticipationResponse:
    with uow:
        record = uow.participations.set_voided(
            course_id, participation_id, payload.voided
        )
        if record is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                "No se encontró la participación en el curso indicado.",
            )
        uow.commit()
    return ParticipationResponse(**record.__dict__)


@app.get(
    "/courses/{course_id}/grade-audit",
    tags=["análisis académico"],
    dependencies=[Depends(require_course_access)],
)
def course_grade_audit(
    course_id: int, request: Request, limit: int = Query(200, ge=1, le=1000)
) -> List[dict]:
    """SEG-10 (H-010): historial de cambios de calificación del curso, más
    reciente primero: qué nota cambió, valor anterior y nuevo, quién y cuándo.
    Solo lectura; visible para el docente del curso y el Administrador."""
    factory = request.app.state.app_context.auth_service._session_factory
    with factory() as session:
        return history_for_course(session, course_id, limit)


@app.get(
    "/courses/{course_id}/weekly-grades",
    response_model=WeeklyGradesResponse,
    tags=["análisis académico"],
    dependencies=[Depends(require_course_access)],
)
def weekly_grades(
    course_id: int,
    cycle_id: int,
    grade_service: GradeAnalysisService = Depends(get_grade_analysis_service),
) -> WeeklyGradesResponse:
    try:
        result = grade_service.weekly_matrix(course_id, cycle_id)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except GradeAnalysisError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return WeeklyGradesResponse(**result)


@app.get(
    "/courses/{course_id}/weekly-grades/details",
    response_model=WeeklyParticipationDetailsResponse,
    tags=["análisis académico"],
    dependencies=[Depends(require_course_access)],
)
def weekly_grade_details(
    course_id: int,
    cycle_id: int,
    student_id: int,
    week: int,
    grade_service: GradeAnalysisService = Depends(get_grade_analysis_service),
) -> WeeklyParticipationDetailsResponse:
    try:
        result = grade_service.weekly_participation_details(
            course_id, cycle_id, student_id, week
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except GradeAnalysisError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return WeeklyParticipationDetailsResponse(**result)


@app.get(
    "/courses/{course_id}/group-event-grades/details",
    tags=["análisis académico"],
    dependencies=[Depends(require_course_access)],
)
def group_event_grade_details(
    course_id: int,
    student_id: int,
    event: str,
    user: AuthenticatedUser = Depends(current_user),
    grade_service: GradeAnalysisService = Depends(get_grade_analysis_service),
) -> dict:
    if user.role not in ("administrador", "docente"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el docente o administrador puede consultar detalles.")
    try:
        return grade_service.event_details(course_id, student_id, event)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except GradeAnalysisError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@app.get(
    "/courses/{course_id}/weekly-group-grades/details",
    response_model=WeeklyGroupExpositionDetailsResponse,
    tags=["análisis académico"],
    dependencies=[Depends(require_course_access)],
)
def weekly_group_grade_details(
    course_id: int,
    cycle_id: int,
    student_id: int,
    week: int,
    grade_service: GradeAnalysisService = Depends(get_grade_analysis_service),
) -> WeeklyGroupExpositionDetailsResponse:
    try:
        result = grade_service.weekly_group_details(
            course_id, cycle_id, student_id, week
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except GradeAnalysisError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return WeeklyGroupExpositionDetailsResponse(**result)


def _member_entries(members) -> List[GroupExpositionMemberEntry]:
    return [
        GroupExpositionMemberEntry(
            student_id=member.student_id,
            present=member.present,
            score=member.score,
            position=member.position,
            comment=member.comment,
            final_score=member.final_score,
        )
        for member in members
    ]


def _group_exposition_response(exposition) -> GroupExpositionResponse:
    return GroupExpositionResponse(
        id=exposition.id,
        course_id=exposition.course_id,
        group_name=exposition.group_name,
        group_score=exposition.group_score,
        members=[member.__dict__ for member in exposition.members],
        created_at=exposition.created_at,
        updated_at=exposition.updated_at,
        class_session_id=exposition.class_session_id,
        group_plan_id=exposition.group_plan_id,
        plan_name=exposition.plan_name,
        comment=exposition.comment,
        duration_seconds=exposition.duration_seconds,
        event=exposition.event,
        selected_id=exposition.selected_id,
    )


@app.post(
    "/courses/{course_id}/selected-group-expositions",
    response_model=SelectedGroupExpositionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["exposiciones"],
    dependencies=[Depends(require_course_access)],
)
def register_selected_group_exposition(
    course_id: int,
    payload: SelectedGroupExpositionRegisterRequest,
    user: AuthenticatedUser = Depends(current_user),
    exposition_service: GroupExpositionService = Depends(get_group_exposition_service),
) -> SelectedGroupExpositionResponse:
    if user.role not in ("administrador", "docente"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el docente o administrador puede registrar grupos.")
    try:
        selected = exposition_service.register_selected(
            course_id,
            payload.group_name,
            payload.member_ids,
            payload.group_plan_id,
            payload.class_session_id,
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidGroupExpositionError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return SelectedGroupExpositionResponse(
        id=selected.id,
        course_id=selected.course_id,
        group_name=selected.group_name,
        member_ids=selected.member_ids,
        selected_at=selected.selected_at,
        group_plan_id=selected.group_plan_id,
        class_session_id=selected.class_session_id,
    )


@app.get(
    "/courses/{course_id}/selected-group-expositions",
    response_model=List[SelectedGroupExpositionResponse],
    tags=["exposiciones"],
    dependencies=[Depends(require_course_access)],
)
def list_selected_group_expositions(
    course_id: int,
    user: AuthenticatedUser = Depends(current_user),
    exposition_service: GroupExpositionService = Depends(get_group_exposition_service),
) -> List[SelectedGroupExpositionResponse]:
    if user.role not in ("administrador", "docente"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el docente o administrador puede consultar grupos.")
    try:
        selected = exposition_service.list_selected(course_id)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return [
        SelectedGroupExpositionResponse(
            id=item.id,
            course_id=item.course_id,
            group_name=item.group_name,
            member_ids=item.member_ids,
            selected_at=item.selected_at,
            group_plan_id=item.group_plan_id,
            class_session_id=item.class_session_id,
        )
        for item in selected
    ]


@app.post(
    "/courses/{course_id}/group-expositions",
    response_model=GroupExpositionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["exposiciones"],
    dependencies=[Depends(require_course_access)],
)
def record_group_exposition(
    course_id: int,
    payload: GroupExpositionCreateRequest,
    exposition_service: GroupExpositionService = Depends(get_group_exposition_service),
) -> GroupExpositionResponse:
    """Registra la nota grupal y las notas individuales del grupo expositor."""
    try:
        exposition = exposition_service.record(
            course_id,
            group_name=payload.group_name,
            group_score=payload.group_score,
            members=_member_entries(payload.members),
            class_session_id=payload.class_session_id,
            group_plan_id=payload.group_plan_id,
            comment=payload.comment,
            duration_seconds=payload.duration_seconds,
            event=payload.event,
            selected_id=payload.selected_id,
        )
    except (CourseNotFoundError, SessionNotFoundError) as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidGroupExpositionError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _group_exposition_response(exposition)


@app.put(
    "/courses/{course_id}/group-expositions/{exposition_id}",
    response_model=GroupExpositionResponse,
    tags=["exposiciones"],
    dependencies=[Depends(require_course_access)],
)
def update_group_exposition(
    course_id: int,
    exposition_id: int,
    payload: GroupExpositionUpdateRequest,
    exposition_service: GroupExpositionService = Depends(get_group_exposition_service),
) -> GroupExpositionResponse:
    """Corrige las notas de una exposición ya registrada."""
    try:
        exposition = exposition_service.update(
            course_id,
            exposition_id,
            group_score=payload.group_score,
            members=_member_entries(payload.members),
            comment=payload.comment,
            duration_seconds=payload.duration_seconds,
            event=payload.event,
        )
    except (CourseNotFoundError, GroupExpositionNotFoundError) as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidGroupExpositionError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _group_exposition_response(exposition)


@app.get(
    "/courses/{course_id}/group-expositions",
    response_model=List[GroupExpositionResponse],
    tags=["exposiciones"],
    dependencies=[Depends(require_course_access)],
)
def list_group_expositions(
    course_id: int,
    limit: int = 200,
    exposition_service: GroupExpositionService = Depends(get_group_exposition_service),
) -> List[GroupExpositionResponse]:
    """Exposiciones calificadas del curso, la más reciente primero."""
    if not 1 <= limit <= 1000:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "El límite debe estar entre 1 y 1000."
        )
    try:
        expositions = exposition_service.list_for_course(course_id, limit=limit)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return [_group_exposition_response(exposition) for exposition in expositions]


@app.get(
    "/courses/{course_id}/group-expositions/{exposition_id}",
    response_model=GroupExpositionResponse,
    tags=["exposiciones"],
    dependencies=[Depends(require_course_access)],
)
def get_group_exposition(
    course_id: int,
    exposition_id: int,
    exposition_service: GroupExpositionService = Depends(get_group_exposition_service),
) -> GroupExpositionResponse:
    try:
        exposition = exposition_service.get(course_id, exposition_id)
    except (CourseNotFoundError, GroupExpositionNotFoundError) as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return _group_exposition_response(exposition)


def _group_plan_response(plan) -> GroupPlanResponse:
    return GroupPlanResponse(
        id=getattr(plan, "id", None),
        course_id=plan.course_id,
        name=plan.name,
        max_group_size=plan.max_group_size,
        groups=[
            StudentGroupResponse(name=group.name, student_ids=group.student_ids)
            for group in plan.groups
        ],
        created_at=plan.created_at,
    )


@app.get(
    "/courses/{course_id}/group-plans",
    response_model=List[GroupPlanResponse],
    tags=["grupos"],
    dependencies=[Depends(require_course_access)],
)
def list_group_plans(
    course_id: int,
    group_service: GroupPlanningService = Depends(get_group_planning_service),
) -> List[GroupPlanResponse]:
    try:
        plans = group_service.list_plans(course_id)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return [_group_plan_response(plan) for plan in plans]


@app.post(
    "/courses/{course_id}/group-plans",
    response_model=GroupPlanResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["grupos"],
    dependencies=[Depends(require_course_access)],
)
def generate_group_plan(
    course_id: int,
    payload: GroupPlanGenerateRequest,
    group_service: GroupPlanningService = Depends(get_group_planning_service),
) -> GroupPlanResponse:
    try:
        plan = group_service.generate(
            course_id,
            max_group_size=payload.max_group_size,
            name=payload.name,
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidGroupPlanError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _group_plan_response(plan)


@app.post(
    "/courses/{course_id}/group-plans/manual",
    response_model=GroupPlanResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["grupos"],
    dependencies=[Depends(require_course_access)],
)
def create_manual_group_plan(
    course_id: int,
    payload: ManualGroupPlanRequest,
    group_service: GroupPlanningService = Depends(get_group_planning_service),
) -> GroupPlanResponse:
    try:
        plan = group_service.create_manual(
            course_id,
            group_count=payload.group_count,
            name=payload.name,
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidGroupPlanError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _group_plan_response(plan)


@app.post(
    "/courses/{course_id}/group-plans/confirm",
    response_model=GroupPlanResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["grupos"],
    dependencies=[Depends(require_course_access)],
)
def confirm_group_plan(
    course_id: int,
    payload: GroupPlanUpdateRequest,
    group_service: GroupPlanningService = Depends(get_group_planning_service),
) -> GroupPlanResponse:
    try:
        plan = group_service.confirm(
            course_id,
            name=payload.name,
            max_group_size=payload.max_group_size,
            groups=[
                StudentGroup(name=group.name, student_ids=group.student_ids)
                for group in payload.groups
            ],
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidGroupPlanError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _group_plan_response(plan)


@app.put(
    "/courses/{course_id}/group-plans/{plan_id}",
    response_model=GroupPlanResponse,
    tags=["grupos"],
    dependencies=[Depends(require_course_access)],
)
def update_group_plan(
    course_id: int,
    plan_id: int,
    payload: GroupPlanUpdateRequest,
    group_service: GroupPlanningService = Depends(get_group_planning_service),
) -> GroupPlanResponse:
    try:
        plan = group_service.update(
            course_id,
            plan_id,
            name=payload.name,
            max_group_size=payload.max_group_size,
            groups=[
                StudentGroup(name=group.name, student_ids=group.student_ids)
                for group in payload.groups
            ],
        )
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except GroupPlanNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidGroupPlanError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _group_plan_response(plan)


@app.delete(
    "/courses/{course_id}/group-plans/{plan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["grupos"],
    dependencies=[Depends(require_course_access)],
)
def delete_group_plan(
    course_id: int,
    plan_id: int,
    group_service: GroupPlanningService = Depends(get_group_planning_service),
) -> Response:
    try:
        group_service.delete(course_id, plan_id)
    except CourseNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except GroupPlanNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------
# Métricas de equidad
# --------------------------------------------------------------------------


@app.get(
    "/courses/{course_id}/fairness-metrics",
    response_model=FairnessMetricsResponse,
    tags=["métricas"],
    dependencies=[Depends(require_course_access)],
)
def fairness_metrics(
    course_id: int, fairness_service=Depends(get_fairness_service)
) -> FairnessMetricsResponse:
    """Gini / CV / std / cobertura calculados sobre el estado actual
    persistido de todos los estudiantes del curso -- no hace falta
    "recorrer todo el historial" para responder esto (ver README).
    """
    metrics = fairness_service.compute_for_course(course_id)
    return FairnessMetricsResponse(course_id=course_id, **metrics)


# --------------------------------------------------------------------------
# HU-A5 / HU-A6 / HU-A7 — Estructura institucional (y lectura para HU-C2)
# --------------------------------------------------------------------------


def _institution_call(action):
    """Traduce los errores del servicio institucional a respuestas HTTP."""
    try:
        return action()
    except InstitutionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except (DuplicateInstitutionError, InstitutionInUseError, InstitutionDisabledError) as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/institutions", response_model=List[UniversityResponse], tags=["institución"])
def list_institutions(
    request: Request,
    only_enabled: bool = False,
    user: AuthenticatedUser = Depends(current_user),
) -> List[UniversityResponse]:
    """Árbol universidad → facultades → especialidades.

    El Administrador ve también los elementos deshabilitados (HU-A5 a A7).
    El docente solo recibe los habilitados, que son los que puede elegir en
    la selección encadenada de HU-C2.
    """
    if user.role == ROLE_STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes acceso a esta información.")
    include_disabled = user.role == ROLE_ADMIN and not only_enabled
    tree = _institution_service(request).tree(include_disabled=include_disabled)
    return [UniversityResponse(**university) for university in tree]


@app.post(
    "/institutions/universities",
    response_model=UniversityResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["institución"],
    dependencies=[Depends(require_admin)],
)
def create_university(payload: InstitutionCreateRequest, request: Request) -> UniversityResponse:
    """HU-A5: registra una universidad (habilitada)."""
    return UniversityResponse(**_institution_call(
        lambda: _institution_service(request).create_university(payload.name)
    ))


@app.patch(
    "/institutions/universities/{university_id}",
    response_model=UniversityResponse,
    tags=["institución"],
    dependencies=[Depends(require_admin)],
)
def update_university(
    university_id: int, payload: InstitutionUpdateRequest, request: Request
) -> UniversityResponse:
    """HU-A5: modifica el nombre o el estado. Deshabilitar la da de baja sin
    borrarla: no se ofrece en selecciones nuevas, pero sus datos siguen."""
    return UniversityResponse(**_institution_call(
        lambda: _institution_service(request).update_university(
            university_id, name=payload.name, enabled=payload.enabled
        )
    ))


@app.delete(
    "/institutions/universities/{university_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["institución"],
    dependencies=[Depends(require_admin)],
)
def delete_university(university_id: int, request: Request) -> Response:
    """HU-A5: solo procede si la universidad no tiene facultades."""
    _institution_call(lambda: _institution_service(request).delete_university(university_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/institutions/universities/{university_id}/faculties",
    response_model=FacultyResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["institución"],
    dependencies=[Depends(require_admin)],
)
def create_faculty(
    university_id: int, payload: InstitutionCreateRequest, request: Request
) -> FacultyResponse:
    """HU-A6: registra una facultad dentro de una universidad habilitada."""
    return FacultyResponse(**_institution_call(
        lambda: _institution_service(request).create_faculty(university_id, payload.name)
    ))


@app.patch(
    "/institutions/faculties/{faculty_id}",
    response_model=FacultyResponse,
    tags=["institución"],
    dependencies=[Depends(require_admin)],
)
def update_faculty(
    faculty_id: int, payload: InstitutionUpdateRequest, request: Request
) -> FacultyResponse:
    return FacultyResponse(**_institution_call(
        lambda: _institution_service(request).update_faculty(
            faculty_id, name=payload.name, enabled=payload.enabled
        )
    ))


@app.delete(
    "/institutions/faculties/{faculty_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["institución"],
    dependencies=[Depends(require_admin)],
)
def delete_faculty(faculty_id: int, request: Request) -> Response:
    """HU-A6: solo procede si la facultad no tiene especialidades."""
    _institution_call(lambda: _institution_service(request).delete_faculty(faculty_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/institutions/faculties/{faculty_id}/specialties",
    response_model=SpecialtyResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["institución"],
    dependencies=[Depends(require_admin)],
)
def create_specialty(
    faculty_id: int, payload: InstitutionCreateRequest, request: Request
) -> SpecialtyResponse:
    """HU-A7: registra una especialidad dentro de una facultad habilitada."""
    return SpecialtyResponse(**_institution_call(
        lambda: _institution_service(request).create_specialty(faculty_id, payload.name)
    ))


@app.patch(
    "/institutions/specialties/{specialty_id}",
    response_model=SpecialtyResponse,
    tags=["institución"],
    dependencies=[Depends(require_admin)],
)
def update_specialty(
    specialty_id: int, payload: InstitutionUpdateRequest, request: Request
) -> SpecialtyResponse:
    return SpecialtyResponse(**_institution_call(
        lambda: _institution_service(request).update_specialty(
            specialty_id, name=payload.name, enabled=payload.enabled
        )
    ))


@app.delete(
    "/institutions/specialties/{specialty_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["institución"],
    dependencies=[Depends(require_admin)],
)
def delete_specialty(specialty_id: int, request: Request) -> Response:
    """HU-A7: solo procede si la especialidad no tiene ciclos académicos."""
    _institution_call(lambda: _institution_service(request).delete_specialty(specialty_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------
# Épica 7 — Actividades rápidas (Sprint 7: HU-Q3, HU-Q5; base de Q1 y Q2)
# --------------------------------------------------------------------------


def _send_results(context, course_id: int, activity_id: int) -> None:
    """CFG-03 (H-015): el correo sale después de responder al docente."""
    try:
        summary = context.quick_activity_email_service.notify_finished(course_id, activity_id)
        if summary.get("result_email_status") != "disabled":
            _LOG.info("correo de resultados actividad=%s %s", activity_id, summary)
    except Exception:   # noqa: BLE001 - un fallo de correo no afecta al quiz
        _LOG.exception("No se pudo enviar el correo de resultados de la actividad %s", activity_id)


def _quick_service(request: Request):
    return request.app.state.app_context.quick_activity_service


def _quick_call(action):
    """Traduce los errores de actividades rápidas a respuestas HTTP."""
    try:
        return action()
    except (QuickActivityNotFoundError, InvalidJoinCodeError) as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except ActivityNotAvailableError as exc:
        # 410 Gone: el código existió, pero ya no está vigente.
        raise HTTPException(status.HTTP_410_GONE, str(exc)) from exc
    except NotEnrolledInCourseError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc)) from exc
    except (AlreadyRespondedError, QuickActivityStateError) as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except InvalidQuickActivityError as exc:
        raise HTTPException(422, str(exc)) from exc


def _require_student(user: AuthenticatedUser) -> AuthenticatedUser:
    if user.role != ROLE_STUDENT:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Solo los estudiantes se unen a las actividades."
        )
    return user


@app.post(
    "/courses/{course_id}/quick-activities",
    response_model=QuickActivityResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
)
def create_quick_activity(
    course_id: int,
    payload: QuickActivityCreateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> QuickActivityResponse:
    """Prepara una actividad rápida (queda en borrador). Las preguntas pueden
    escribirse a mano o venir de la generación de HU-Q1 con este formato."""
    activity = _quick_call(lambda: _quick_service(request).create(
        course_id,
        created_by_user_id=user.id,
        title=payload.title,
        questions=[question.model_dump() for question in payload.questions],
        class_session_id=payload.class_session_id,
        allow_multiple_responses=payload.allow_multiple_responses,
        mode=payload.mode,
        question_seconds=payload.question_seconds,
    ))
    return QuickActivityResponse(**activity)


@app.get(
    "/courses/{course_id}/quick-activities",
    response_model=List[QuickActivityResponse],
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
)
def list_quick_activities(course_id: int, request: Request) -> List[QuickActivityResponse]:
    return [
        QuickActivityResponse(**activity)
        for activity in _quick_service(request).list_for_course(course_id)
    ]


@app.get(
    "/courses/{course_id}/quick-activities/{activity_id}",
    response_model=QuickActivityResponse,
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
)
def get_quick_activity(course_id: int, activity_id: int, request: Request) -> QuickActivityResponse:
    return QuickActivityResponse(**_quick_call(
        lambda: _quick_service(request).get(course_id, activity_id)
    ))


@app.post(
    "/courses/{course_id}/quick-activities/{activity_id}/publish",
    response_model=QuickActivityResponse,
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
)
def publish_quick_activity(
    course_id: int,
    activity_id: int,
    payload: QuickActivityPublishRequest,
    request: Request,
) -> QuickActivityResponse:
    """Publica la actividad con un código temporal y su enlace de ingreso
    (`join_url`, el que codificará el QR de HU-Q2). Publicarla otra vez
    extiende la vigencia y conserva el código."""
    return QuickActivityResponse(**_quick_call(lambda: _quick_service(request).publish(
        course_id,
        activity_id,
        duration_minutes=payload.duration_minutes,
        allow_multiple_responses=payload.allow_multiple_responses,
    )))


@app.post(
    "/courses/{course_id}/quick-activities/{activity_id}/close",
    response_model=QuickActivityResponse,
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
)
def close_quick_activity(
    course_id: int, activity_id: int, request: Request, background: BackgroundTasks
) -> QuickActivityResponse:
    """Cierra la actividad: el código deja de aceptar ingresos y envíos."""
    result = _quick_call(
        lambda: _quick_service(request).close(course_id, activity_id)
    )
    if result["mode"] == "live":
        background.add_task(_send_results, request.app.state.app_context, course_id, activity_id)
    return QuickActivityResponse(**result)


@app.get(
    "/courses/{course_id}/quick-activities/{activity_id}/responses",
    response_model=QuickActivityResponsesResponse,
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
)
def list_quick_activity_responses(
    course_id: int, activity_id: int, request: Request
) -> QuickActivityResponsesResponse:
    """HU-Q3: respuestas registradas, cada una con la cuenta y la matrícula
    del estudiante que la envió (insumo de los resultados de HU-Q4)."""
    return QuickActivityResponsesResponse(**_quick_call(
        lambda: _quick_service(request).responses(course_id, activity_id)
    ))


@app.get(
    "/courses/{course_id}/quick-activities/{activity_id}/results",
    response_model=QuickActivityResultsResponse,
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
)
def quick_activity_results(
    course_id: int, activity_id: int, request: Request
) -> QuickActivityResultsResponse:
    """HU-Q4: resultados para conocer el nivel de comprensión del grupo:
    participación, % de aciertos y distribución por pregunta, aciertos por
    estudiante y promedio del grupo con su nivel (alto/medio/bajo)."""
    return QuickActivityResultsResponse(**_quick_call(
        lambda: _quick_service(request).results(course_id, activity_id)
    ))


@app.post(
    "/student/quick-activities/join",
    response_model=StudentQuickActivityResponse,
    tags=["actividades rápidas"],
)
def join_quick_activity(
    payload: QuickActivityJoinRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> StudentQuickActivityResponse:
    """HU-Q5: el estudiante ingresa el código (o abre el enlace del QR).

    Valida que el código esté vigente (404 si no existe; 410 si venció o se
    cerró), que el estudiante pertenezca al curso (403) y que no haya
    respondido ya, salvo que el docente permita varios envíos (409).
    """
    _require_student(user)
    limiter = request.app.state.app_context.rate_limit_service
    try:
        # SEG-02 (H-028): solo cuentan los códigos inexistentes.
        limiter.hit("join", str(user.id), settings.join_attempts_per_minute(), 60, record=False)
    except RateLimitedError as exc:
        raise _too_many(exc, "Demasiados códigos incorrectos.") from None
    try:
        return StudentQuickActivityResponse(**_quick_call(
            lambda: _quick_service(request).join(user.id, payload.code)
        ))
    except HTTPException as exc:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            limiter.record("join", str(user.id))
        raise


@app.post(
    "/student/quick-activities/{activity_id}/responses",
    response_model=QuickActivitySubmitResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["actividades rápidas"],
)
def submit_quick_activity(
    activity_id: int,
    payload: QuickActivitySubmitRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> QuickActivitySubmitResponse:
    """HU-Q3: registra las respuestas, asociadas a la cuenta del estudiante.
    Vuelve a aplicar las validaciones de HU-Q5."""
    _require_student(user)
    return QuickActivitySubmitResponse(**_quick_call(
        lambda: _quick_service(request).submit(
            user.id,
            activity_id,
            payload.code,
            [answer.model_dump() for answer in payload.answers],
        )
    ))


@app.get(
    "/student/quick-activities/responses",
    response_model=List[StudentQuickSubmissionResponse],
    tags=["actividades rápidas"],
)
def list_my_quick_submissions(
    request: Request, user: AuthenticatedUser = Depends(current_user)
) -> List[StudentQuickSubmissionResponse]:
    """Envíos propios del estudiante (sin notas ni respuestas correctas)."""
    _require_student(user)
    return [
        StudentQuickSubmissionResponse(**item)
        for item in _quick_service(request).student_submissions(user.id)
    ]


def _wayground_service(request: Request):
    return request.app.state.app_context.wayground_service


def _wayground_call(action):
    try:
        return action()
    except WaygroundActivityNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except WaygroundActivityStateError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except WaygroundImportError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post(
    "/courses/{course_id}/wayground-activities",
    response_model=WaygroundActivityResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["cacería Wayground"],
    dependencies=[Depends(require_course_access)],
)
def create_wayground_activity(
    course_id: int,
    payload: WaygroundActivityCreateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> WaygroundActivityResponse:
    return WaygroundActivityResponse(**_wayground_call(
        lambda: _wayground_service(request).create(
            course_id,
            created_by_user_id=user.id,
            title=payload.title,
            external_url=payload.external_url,
            activity_date=payload.activity_date,
        )
    ))


@app.get(
    "/courses/{course_id}/wayground-activities",
    response_model=List[WaygroundActivityResponse],
    tags=["cacería Wayground"],
    dependencies=[Depends(require_course_access)],
)
def list_wayground_activities(course_id: int, request: Request) -> List[WaygroundActivityResponse]:
    return [
        WaygroundActivityResponse(**activity)
        for activity in _wayground_service(request).list_for_course(course_id)
    ]


@app.post(
    "/courses/{course_id}/wayground-activities/{activity_id}/preview",
    response_model=WaygroundImportPreviewResponse,
    tags=["cacería Wayground"],
    dependencies=[Depends(require_course_access)],
)
def preview_wayground_results(
    course_id: int,
    activity_id: int,
    request: Request,
    file: UploadFile = File(...),
) -> WaygroundImportPreviewResponse:
    file_data = file.file.read(MAX_IMPORT_FILE_BYTES + 1)
    return WaygroundImportPreviewResponse(**_wayground_call(
        lambda: _wayground_service(request).preview(
            course_id, activity_id, file.filename or "", file_data
        )
    ))


@app.post(
    "/courses/{course_id}/wayground-activities/{activity_id}/results",
    response_model=WaygroundResultsResponse,
    tags=["cacería Wayground"],
    dependencies=[Depends(require_course_access)],
)
def import_wayground_results(
    course_id: int,
    activity_id: int,
    request: Request,
    file: UploadFile = File(...),
    assignments: str = Form(...),
) -> WaygroundResultsResponse:
    file_data = file.file.read(MAX_IMPORT_FILE_BYTES + 1)
    try:
        parsed_assignments = json.loads(assignments)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            422,
            "La asignación de estudiantes no tiene un formato JSON válido.",
        ) from exc
    if not isinstance(parsed_assignments, list):
        raise HTTPException(
            422,
            "La asignación debe ser una lista de filas y estudiantes.",
        )
    return WaygroundResultsResponse(**_wayground_call(
        lambda: _wayground_service(request).import_results(
            course_id,
            activity_id,
            file.filename or "",
            file_data,
            parsed_assignments,
        )
    ))


@app.get(
    "/courses/{course_id}/wayground-activities/{activity_id}/results",
    response_model=WaygroundResultsResponse,
    tags=["cacería Wayground"],
    dependencies=[Depends(require_course_access)],
)
def get_wayground_results(
    course_id: int, activity_id: int, request: Request
) -> WaygroundResultsResponse:
    return WaygroundResultsResponse(**_wayground_call(
        lambda: _wayground_service(request).results(course_id, activity_id)
    ))



# --------------------------------------------------------------------------
# HU-Q2 — Código QR del enlace de ingreso
# --------------------------------------------------------------------------


def _public_base_url(request: Request) -> str:
    """Dirección pública de la aplicación para el enlace del QR.

    `PUBLIC_BASE_URL` (si se configura) tiene prioridad. Si no, se usa la del
    request; detrás del proxy de Render el servicio recibe HTTP, así que se
    respeta `X-Forwarded-Proto` para que el QR apunte a `https://`.
    """
    configured = settings.public_base_url()
    if configured or settings.is_production():
        # En producción nunca se deriva el dominio de cabeceras del cliente.
        return configured
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{scheme}://{host.split(',')[0].strip()}"


@app.get(
    "/courses/{course_id}/quick-activities/{activity_id}/qr.svg",
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
    response_class=Response,
)
def quick_activity_qr(course_id: int, activity_id: int, request: Request) -> Response:
    """Imagen QR (SVG) con el enlace `/?actividad=CÓDIGO`. Al escanearlo, el
    estudiante entra directamente a la actividad (HU-Q5)."""
    import io

    import segno

    activity = _quick_call(lambda: _quick_service(request).get(course_id, activity_id))
    if not activity["join_code"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "Publica la actividad para generar su QR.")
    url = f"{_public_base_url(request)}/?actividad={activity['join_code']}"
    buffer = io.BytesIO()
    segno.make(url, error="m").save(buffer, kind="svg", scale=10, border=2, dark="#0d2557")
    return Response(
        buffer.getvalue(),
        media_type="image/svg+xml",
        headers={"Cache-Control": "no-store", "X-Join-Url": url},
    )


# --------------------------------------------------------------------------
# Quiz en vivo (tipo Kahoot / Quizizz)
# --------------------------------------------------------------------------


@app.get(
    "/courses/{course_id}/weekly-caceria-scores",
    tags=["análisis académico"],
)
def weekly_caceria_scores(
    course_id: int,
    cycle_id: int,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> dict:
    if user.role not in ("administrador", "docente"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el docente o administrador puede consultar este análisis.")
    if not request.app.state.app_context.auth_service.has_course_access(user, course_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No se encontró el curso autorizado.")
    try:
        return _quick_service(request).weekly_caceria_matrix(course_id, cycle_id)
    except QuickActivityNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@app.get(
    "/courses/{course_id}/live-ranking",
    response_model=CumulativeLiveRankingResponse,
    tags=["actividades rápidas"],
)
def cumulative_live_ranking(
    course_id: int,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> CumulativeLiveRankingResponse:
    """Ranking acumulado de quizzes en vivo para usuarios con acceso al curso."""
    if not request.app.state.app_context.auth_service.has_course_access(user, course_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No se encontró el curso autorizado.")
    return CumulativeLiveRankingResponse(**_quick_call(
        lambda: _quick_service(request).cumulative_live_ranking(
            course_id,
            student_user_id=user.id if user.role == "estudiante" else None,
        )
    ))


@app.get(
    "/courses/{course_id}/quick-activities/{activity_id}/live",
    response_model=LiveTeacherStateResponse,
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
)
def live_state_teacher(course_id: int, activity_id: int, request: Request) -> LiveTeacherStateResponse:
    """Estado para la pantalla que proyecta el docente: participantes en la
    sala, pregunta en curso, cuántos respondieron y, al cerrar la pregunta,
    la distribución de respuestas y el ranking."""
    return LiveTeacherStateResponse(**_quick_call(
        lambda: _quick_service(request).live_state_for_teacher(course_id, activity_id)
    ))


@app.post(
    "/courses/{course_id}/quick-activities/{activity_id}/live/advance",
    response_model=LiveTeacherStateResponse,
    tags=["actividades rápidas"],
    dependencies=[Depends(require_course_access)],
)
def live_advance(
    course_id: int, activity_id: int, request: Request, background: BackgroundTasks,
    payload: Optional[LiveAdvanceRequest] = None,
) -> LiveTeacherStateResponse:
    """Avanza el quiz: sala → pregunta → resultados → siguiente → … → podio.
    Si la pantalla estaba desactualizada, devuelve el estado actual sin avanzar."""
    seen = payload or LiveAdvanceRequest()
    result = _quick_call(
        lambda: _quick_service(request).live_advance(
            course_id, activity_id, seen.from_phase, seen.from_position
        )
    )
    if result["phase"] == "finished":
        email = request.app.state.app_context.quick_activity_email_service
        result["result_email_status"] = "queued" if email.settings.enabled else "disabled"
        background.add_task(_send_results, request.app.state.app_context, course_id, activity_id)
    return LiveTeacherStateResponse(**result)


@app.get(
    "/student/quick-activities/{activity_id}/live",
    response_model=LiveStudentStateResponse,
    tags=["actividades rápidas"],
)
async def live_state_student(
    activity_id: int, request: Request, user: AuthenticatedUser = Depends(current_user)
) -> LiveStudentStateResponse:
    _require_student(user)
    # REN-02: es la petición más frecuente. Si el estado está en memoria se
    # responde aquí mismo, sin ocupar un hilo ni una conexión.
    state = _quick_service(request).live_state_from_memory(user.id, activity_id)
    if state is not None:
        return LiveStudentStateResponse(**state)
    return await run_in_threadpool(_live_state_student, activity_id, request, user)


def _live_state_student(activity_id: int, request: Request, user: AuthenticatedUser) -> LiveStudentStateResponse:
    return LiveStudentStateResponse(**_quick_call(
        lambda: _quick_service(request).live_state_for_student(user.id, activity_id)
    ))


@app.post(
    "/student/quick-activities/{activity_id}/live/answers",
    response_model=LiveAnswerResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["actividades rápidas"],
)
def live_answer(
    activity_id: int,
    payload: LiveAnswerRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
) -> LiveAnswerResponse:
    """Registra la respuesta a la pregunta en curso (una por pregunta, dentro
    del tiempo). El puntaje se calcula con el reloj del servidor."""
    _require_student(user)
    return LiveAnswerResponse(**_quick_call(
        lambda: _quick_service(request).live_answer(
            user.id, activity_id, payload.question_id, payload.selected_option,
            payload.selected_options, payload.answer_text,
        )
    ))

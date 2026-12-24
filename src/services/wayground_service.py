"""Importación revisada de resultados de sesiones de Wayground."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO
from pathlib import PurePath
import re
import unicodedata
from typing import Callable, Optional, Sequence
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
import zipfile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from src.repositories.sqlalchemy.models import (
    CourseORM,
    StudentORM,
    WaygroundActivityORM,
    WaygroundResultORM,
)
from src.services.material_service import MAX_OFFICE_ENTRIES, MAX_OFFICE_UNCOMPRESSED_BYTES

SessionFactory = Callable[[], Session]
MAX_IMPORT_FILE_BYTES = 10 * 1024 * 1024
MAX_REPORT_ROWS = 5000
MAX_REPORT_COLUMNS = 200
RANKING_TIMEZONE = ZoneInfo("America/Lima")

_NAME_HEADERS = {
    "name", "student", "student name", "participant", "participant name",
    "player", "player name", "username", "nickname", "nombre", "nombre del estudiante",
    "nombre del participante", "student id", "student code", "codigo de estudiante",
}
_RANKING_POINT_HEADERS = {
    "points", "points earned", "points scored", "puntos", "puntos obtenidos",
}
_OPTIONAL_HEADERS = {
    "score": {"score", "total score", "scores", "puntaje", "puntuacion", "calificacion"},
    "accuracy": {"accuracy", "accuracy percent", "precision", "exactitud"},
    "source_rank": {"rank", "position", "puesto", "posicion"},
    "first_name": {"first name", "given name", "nombres"},
    "last_name": {"last name", "surname", "apellidos"},
    "questions_attempted": {
        "total questions attempted", "questions attempted", "preguntas respondidas",
    },
    "correct": {"correct", "correct answers", "correctas", "respuestas correctas"},
    "yet_to_be_graded": {"yet to be graded", "pending grading", "por calificar"},
    "partially_correct": {"partially correct", "partially correct answers", "parcialmente correctas"},
    "incorrect": {"incorrect", "incorrect answers", "incorrectas", "respuestas incorrectas"},
    "ungraded": {"ungraded", "not graded", "sin calificar"},
    "unattempted": {
        "unattempted", "unattempted questions", "not attempted", "skipped",
        "sin responder", "no respondidas",
    },
    "time_taken": {
        "time taken", "total time taken", "total time", "duration",
        "tiempo empleado", "tiempo",
    },
    "reported_points": {"points", "points earned", "points scored", "puntos", "puntos obtenidos"},
    "total_points": {"total points", "maximum points", "max points", "puntos totales"},
    "started_at": {"started at", "start time", "inicio"},
    "info": {"info", "information"},
    "accommodations": {"accommodations", "adaptaciones"},
}
_AGGREGATE_NAMES = {"average", "class average", "total", "overall", "median", "promedio"}


class WaygroundActivityNotFoundError(LookupError):
    """La integración no existe o no pertenece al curso indicado."""


class WaygroundActivityStateError(ValueError):
    """La integración ya se importó o no admite esta operación."""


class WaygroundImportError(ValueError):
    """El archivo o la asignación del reporte no es válida."""


def _normalize_header(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or "").casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", text))


def _normalize_code(value: str) -> str:
    return "".join(unicodedata.normalize("NFKC", value).split()).casefold()


def _display_value(value: object) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip() or None


def _bindings(headers: Sequence[object]) -> Optional[dict[str, int]]:
    normalized = [_normalize_header(header) for header in headers]

    def find(aliases: set[str]) -> Optional[int]:
        return next((index for index, value in enumerate(normalized) if value in aliases), None)

    name_index = find(_NAME_HEADERS)
    score_index = find(_OPTIONAL_HEADERS["score"])
    points_index = score_index if score_index is not None else find(
        _RANKING_POINT_HEADERS
    )
    if name_index is None or points_index is None:
        first_name_index = find(_OPTIONAL_HEADERS["first_name"])
        last_name_index = find(_OPTIONAL_HEADERS["last_name"])
        if points_index is None or (name_index is None and first_name_index is None
                                    and last_name_index is None):
            return None
    else:
        first_name_index = find(_OPTIONAL_HEADERS["first_name"])
        last_name_index = find(_OPTIONAL_HEADERS["last_name"])
    fields = {"name": name_index, "points": points_index}
    if first_name_index is not None:
        fields["first_name"] = first_name_index
    if last_name_index is not None:
        fields["last_name"] = last_name_index
    for field, aliases in _OPTIONAL_HEADERS.items():
        index = find(aliases)
        if index is not None:
            fields[field] = index
    return fields


def _parse_points(value: object, row_number: int) -> int:
    if isinstance(value, bool) or value is None:
        raise WaygroundImportError(
            f"La fila {row_number} no contiene un puntaje numérico."
        )
    text = str(value).strip().replace("\u00a0", "").replace(" ", "")
    if not text:
        raise WaygroundImportError(
            f"La fila {row_number} no contiene un puntaje numérico."
        )
    if "," in text and "." in text:
        decimal_separator = "," if text.rfind(",") > text.rfind(".") else "."
        thousands_separator = "." if decimal_separator == "," else ","
        text = text.replace(thousands_separator, "")
        if decimal_separator == ",":
            text = text.replace(",", ".")
    elif "," in text:
        parts = text.split(",")
        if len(parts) > 2 and not all(len(part) == 3 for part in parts[1:]):
            raise WaygroundImportError(
                f"El puntaje de la fila {row_number} tiene separadores inválidos."
            )
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
            text = "".join(parts)
        else:
            text = text.replace(",", ".")
    elif text.count(".") > 1:
        parts = text.split(".")
        if all(len(part) == 3 for part in parts[1:]):
            text = "".join(parts)
    try:
        points = Decimal(text)
    except InvalidOperation as exc:
        raise WaygroundImportError(
            f"El puntaje de la fila {row_number} no es numérico."
        ) from exc
    if not points.is_finite() or points < 0 or points > 100_000_000:
        raise WaygroundImportError(
            f"El puntaje de la fila {row_number} debe estar entre 0 y 100 000 000."
        )
    if points != points.to_integral_value():
        raise WaygroundImportError(
            f"El puntaje de la fila {row_number} debe ser un número entero."
        )
    return int(points)


def _rows_from_sheet(rows: Sequence[Sequence[object]], sheet_name: str = "") -> Optional[dict]:
    for header_index, headers in enumerate(rows[:20]):
        bindings = _bindings(headers)
        if bindings is None:
            continue
        records = []
        for row_number, values in enumerate(rows[header_index + 1:], start=header_index + 2):
            if not any(value is not None and str(value).strip() for value in values):
                continue
            name_index = bindings.get("name")
            name_value = (
                values[name_index] if name_index is not None and name_index < len(values)
                else None
            )
            source_name = _display_value(name_value)
            if not source_name:
                name_parts = []
                for field in ("first_name", "last_name"):
                    index = bindings.get(field)
                    if index is not None and index < len(values):
                        part = _display_value(values[index])
                        if part:
                            name_parts.append(part)
                source_name = " ".join(part for part in name_parts if part) or None
            if source_name and _normalize_header(source_name) in _AGGREGATE_NAMES:
                continue
            if not source_name:
                raise WaygroundImportError(
                    f"La fila {row_number} tiene datos pero no un nombre/código de estudiante."
                )
            points_index = bindings["points"]
            point_value = values[points_index] if points_index < len(values) else None
            record = {
                "source_row": row_number,
                "source_name": source_name,
                "points": _parse_points(point_value, row_number),
            }
            for field in _OPTIONAL_HEADERS:
                index = bindings.get(field)
                value = values[index] if index is not None and index < len(values) else None
                record[field] = _display_value(value)
            records.append(record)
            if len(records) > MAX_REPORT_ROWS:
                raise WaygroundImportError(
                    f"El reporte excede el máximo de {MAX_REPORT_ROWS} estudiantes."
                )
        return {
            "headers": headers,
            "rows": records,
            "sheet_name": sheet_name,
            "point_header": str(headers[bindings["points"]]),
        }
    return None


def _parse_csv(file_data: bytes) -> dict:
    try:
        text = file_data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = file_data.decode("utf-16")
        except UnicodeDecodeError:
            try:
                text = file_data.decode("cp1252")
            except UnicodeDecodeError as exc:
                raise WaygroundImportError(
                    "No se pudo interpretar la codificación del CSV."
                ) from exc
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(StringIO(text), dialect)
    rows = []
    for row in reader:
        rows.append(row[:MAX_REPORT_COLUMNS])
        if len(rows) > MAX_REPORT_ROWS + 20:
            raise WaygroundImportError(
                f"El reporte excede el máximo de {MAX_REPORT_ROWS} estudiantes."
            )
    parsed = _rows_from_sheet(rows, "CSV")
    if parsed is None:
        raise WaygroundImportError(
            "No encontré columnas de estudiante y puntaje. El reporte debe incluir "
            "Name/Student/Participant/Player Name y Score o Points."
        )
    if not parsed["rows"]:
        raise WaygroundImportError("El reporte no contiene resultados de participantes.")
    return parsed


def _check_xlsx_package(file_data: bytes) -> None:
    """Rechaza paquetes .xlsx con demasiados componentes o que se expanden en exceso."""
    try:
        with zipfile.ZipFile(BytesIO(file_data)) as archive:
            entries = archive.infolist()
            if (
                len(entries) > MAX_OFFICE_ENTRIES
                or sum(entry.file_size for entry in entries) > MAX_OFFICE_UNCOMPRESSED_BYTES
            ):
                raise WaygroundImportError(
                    "El contenido descomprimido del reporte supera el límite permitido."
                )
    except zipfile.BadZipFile as exc:
        raise WaygroundImportError("El archivo Excel está dañado o no es un .xlsx válido.") from exc


def _parse_xlsx(file_data: bytes) -> dict:
    _check_xlsx_package(file_data)
    try:
        workbook = load_workbook(BytesIO(file_data), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, OSError, ValueError) as exc:
        raise WaygroundImportError("El archivo Excel está dañado o no es un .xlsx válido.") from exc
    try:
        candidates = []
        for worksheet in workbook.worksheets:
            if worksheet.max_row > MAX_REPORT_ROWS + 20:
                raise WaygroundImportError(
                    f"La hoja {worksheet.title} excede el máximo de "
                    f"{MAX_REPORT_ROWS} estudiantes."
                )
            values = list(worksheet.iter_rows(
                max_row=min(worksheet.max_row, MAX_REPORT_ROWS + 20),
                max_col=min(worksheet.max_column, MAX_REPORT_COLUMNS),
            ))
            values = [
                tuple(_excel_cell_value(cell) for cell in row)
                for row in values
            ]
            parsed = _rows_from_sheet(values, worksheet.title)
            if parsed is not None:
                preferred = any(token in worksheet.title.casefold() for token in (
                    "participant", "student", "player", "estudiante",
                ))
                candidates.append((preferred, len(parsed["rows"]), parsed))
        if not candidates:
            raise WaygroundImportError(
                "No encontré una hoja con columnas de estudiante y puntaje. "
                "El reporte debe incluir Name/Student/Participant/Player Name "
                "y Score o Points."
            )
        selected = max(candidates, key=lambda item: (item[0], item[1]))[2]
        if not selected["rows"]:
            raise WaygroundImportError("El reporte no contiene resultados de participantes.")
        return selected
    finally:
        workbook.close()


def parse_wayground_report(filename: str, file_data: bytes) -> dict:
    """Lee la hoja de participantes de un exportado .xlsx o .csv."""
    if not file_data:
        raise WaygroundImportError("El archivo está vacío.")
    if len(file_data) > MAX_IMPORT_FILE_BYTES:
        raise WaygroundImportError("El archivo supera el límite de 10 MB.")
    extension = PurePath(filename or "").suffix.casefold()
    if extension == ".csv":
        return _parse_csv(file_data)
    if extension == ".xlsx":
        return _parse_xlsx(file_data)
    raise WaygroundImportError("Formato no compatible. Sube el reporte .xlsx o .csv.")


def _excel_cell_value(cell) -> object:
    value = cell.value
    number_format = cell.number_format or ""
    if (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and re.fullmatch(r"0+", number_format)
    ):
        return str(int(value)).zfill(len(number_format))
    return value


class WaygroundIntegrationService:
    def __init__(
        self,
        session_factory: SessionFactory,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ):
        self._session_factory = session_factory
        self._clock = clock

    def create(
        self,
        course_id: int,
        created_by_user_id: int,
        title: str,
        external_url: str,
        activity_date: Optional[date] = None,
    ) -> dict:
        cleaned_title = " ".join((title or "").split())
        if not cleaned_title:
            raise WaygroundImportError("La cacería necesita un título.")
        cleaned_url = self._validate_url(external_url)
        if activity_date is None:
            now = self._clock()
            if now.tzinfo is None:
                now = now.replace(tzinfo=timezone.utc)
            activity_date = now.astimezone(RANKING_TIMEZONE).date()
        with self._session_factory() as session:
            course = session.get(CourseORM, course_id)
            if course is None:
                raise WaygroundActivityNotFoundError(f"Curso {course_id} no encontrado.")
            if course.enabled is False:
                raise WaygroundActivityStateError(
                    "El curso está deshabilitado y no admite nuevas cacerías."
                )
            activity = WaygroundActivityORM(
                course_id=course_id,
                created_by_user_id=created_by_user_id,
                title=cleaned_title,
                external_url=cleaned_url,
                activity_date=activity_date,
            )
            session.add(activity)
            session.commit()
            return self._activity_dict(activity, 0)

    def list_for_course(self, course_id: int) -> list[dict]:
        with self._session_factory() as session:
            activities = session.execute(
                select(WaygroundActivityORM)
                .where(WaygroundActivityORM.course_id == course_id)
                .options(selectinload(WaygroundActivityORM.results))
                .order_by(WaygroundActivityORM.created_at.desc(), WaygroundActivityORM.id.desc())
            ).scalars().all()
            return [
                self._activity_dict(activity, len(activity.results))
                for activity in activities
            ]

    def preview(self, course_id: int, activity_id: int, filename: str, file_data: bytes) -> dict:
        parsed = parse_wayground_report(filename, file_data)
        with self._session_factory() as session:
            activity = self._activity(session, course_id, activity_id)
            self._ensure_not_imported(activity)
            roster = session.execute(
                select(StudentORM).where(
                    StudentORM.course_id == course_id,
                    StudentORM.active.is_(True),
                ).order_by(StudentORM.display_name, StudentORM.external_ref)
            ).scalars().all()
            by_code: dict[str, list[StudentORM]] = defaultdict(list)
            for student in roster:
                by_code[_normalize_code(student.external_ref)].append(student)
            source_counts = Counter(_normalize_code(row["source_name"]) for row in parsed["rows"])
            rows = []
            for row in parsed["rows"]:
                matches = by_code.get(_normalize_code(row["source_name"]), [])
                suggestion = (
                    matches[0].id
                    if len(matches) == 1
                    and source_counts[_normalize_code(row["source_name"])] == 1
                    else None
                )
                rows.append({
                    **row,
                    "suggested_student_id": suggestion,
                    "match_status": "matched" if suggestion is not None else "needs_review",
                })
            return {
                "activity": self._activity_dict(activity, 0),
                "point_field": parsed["point_header"],
                "sheet_name": parsed["sheet_name"],
                "students": [
                    {
                        "student_id": student.id,
                        "student_code": student.external_ref,
                        "student_name": student.display_name,
                    }
                    for student in roster
                ],
                "rows": rows,
            }

    def import_results(
        self,
        course_id: int,
        activity_id: int,
        filename: str,
        file_data: bytes,
        assignments: Sequence[dict],
    ) -> dict:
        parsed = parse_wayground_report(filename, file_data)
        row_numbers = {row["source_row"] for row in parsed["rows"]}
        assignment_by_row: dict[int, int] = {}
        for assignment in assignments:
            try:
                row_number = int(assignment["source_row"])
                student_id = int(assignment["student_id"])
            except (KeyError, TypeError, ValueError) as exc:
                raise WaygroundImportError("La asignación de estudiantes está mal formada.") from exc
            if row_number in assignment_by_row:
                raise WaygroundImportError("Hay una fila del reporte asignada más de una vez.")
            assignment_by_row[row_number] = student_id
        if set(assignment_by_row) != row_numbers:
            raise WaygroundImportError(
                "Debes asignar cada fila del reporte a un estudiante antes de cargar."
            )
        student_ids = list(assignment_by_row.values())
        if len(student_ids) != len(set(student_ids)):
            raise WaygroundImportError(
                "Un estudiante no puede aparecer más de una vez en el mismo reporte."
            )

        with self._session_factory() as session:
            activity = self._activity(session, course_id, activity_id, lock=True)
            self._ensure_not_imported(activity)
            students = session.execute(
                select(StudentORM).where(
                    StudentORM.course_id == course_id,
                    StudentORM.active.is_(True),
                    StudentORM.id.in_(student_ids),
                )
            ).scalars().all()
            active_student_ids = {student.id for student in students}
            if active_student_ids != set(student_ids):
                raise WaygroundImportError(
                    "Una asignación no pertenece a un estudiante activo de este curso."
                )
            results = [
                WaygroundResultORM(
                    activity_id=activity.id,
                    student_id=assignment_by_row[row["source_row"]],
                    source_name=row["source_name"],
                    points=row["points"],
                    score=row["score"],
                    accuracy=row["accuracy"],
                    source_rank=row["source_rank"],
                    first_name=row["first_name"],
                    last_name=row["last_name"],
                    questions_attempted=row["questions_attempted"],
                    correct=row["correct"],
                    yet_to_be_graded=row["yet_to_be_graded"],
                    partially_correct=row["partially_correct"],
                    incorrect=row["incorrect"],
                    ungraded=row["ungraded"],
                    unattempted=row["unattempted"],
                    time_taken=row["time_taken"],
                    reported_points=row["reported_points"],
                    total_points=row["total_points"],
                    started_at=row["started_at"],
                    info=row["info"],
                    accommodations=row["accommodations"],
                )
                for row in parsed["rows"]
            ]
            activity.imported_at = self._clock()
            session.add_all(results)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise WaygroundActivityStateError(
                    "Los resultados ya se cargaron o hubo una carga simultánea. "
                    "Actualiza la lista antes de continuar."
                ) from exc
            return {
                "activity": self._activity_dict(activity, len(results)),
                "results": self._results_list(results),
            }

    def results(self, course_id: int, activity_id: int) -> dict:
        with self._session_factory() as session:
            activity = session.execute(
                select(WaygroundActivityORM)
                .where(
                    WaygroundActivityORM.id == activity_id,
                    WaygroundActivityORM.course_id == course_id,
                )
                .options(
                    selectinload(WaygroundActivityORM.results)
                    .selectinload(WaygroundResultORM.student)
                )
            ).scalar_one_or_none()
            if activity is None:
                raise WaygroundActivityNotFoundError("No se encontró la cacería Wayground.")
            if activity.imported_at is None:
                raise WaygroundActivityStateError(
                    "Todavía no se han cargado resultados para esta cacería."
                )
            return {
                "activity": self._activity_dict(activity, len(activity.results)),
                "results": self._results_list(activity.results),
            }

    @staticmethod
    def _validate_url(value: str) -> str:
        cleaned = (value or "").strip()
        if len(cleaned) > 2048:
            raise WaygroundImportError("El enlace supera el máximo de 2048 caracteres.")
        try:
            parsed = urlsplit(cleaned)
            hostname = (parsed.hostname or "").casefold().rstrip(".")
        except ValueError as exc:
            raise WaygroundImportError("El enlace de Wayground no es válido.") from exc
        allowed = ("wayground.com", "quizizz.com")
        if (
            parsed.scheme.casefold() != "https"
            or not any(hostname == domain or hostname.endswith(f".{domain}") for domain in allowed)
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise WaygroundImportError(
                "Usa un enlace HTTPS de wayground.com o quizizz.com."
            )
        return cleaned

    @staticmethod
    def _activity(
        session: Session, course_id: int, activity_id: int, lock: bool = False
    ) -> WaygroundActivityORM:
        query = select(WaygroundActivityORM).where(
            WaygroundActivityORM.id == activity_id,
            WaygroundActivityORM.course_id == course_id,
        )
        if lock:
            query = query.with_for_update()
        activity = session.execute(query).scalar_one_or_none()
        if activity is None:
            raise WaygroundActivityNotFoundError("No se encontró la cacería Wayground.")
        return activity

    @staticmethod
    def _ensure_not_imported(activity: WaygroundActivityORM) -> None:
        if activity.imported_at is not None:
            raise WaygroundActivityStateError("Los resultados de esta cacería ya se cargaron.")

    @staticmethod
    def _activity_dict(
        activity: WaygroundActivityORM,
        result_count: int,
    ) -> dict:
        return {
            "id": activity.id,
            "course_id": activity.course_id,
            "title": activity.title,
            "external_url": activity.external_url,
            "activity_date": activity.activity_date,
            "created_at": activity.created_at,
            "imported_at": activity.imported_at,
            "imported_student_count": result_count,
            "is_imported": activity.imported_at is not None,
        }

    @staticmethod
    def _results_list(results: Sequence[WaygroundResultORM]) -> list[dict]:
        return [
            {
                "student_id": result.student_id,
                "student_code": result.student.external_ref,
                "student_name": result.student.display_name,
                "source_name": result.source_name,
                "points": result.points,
                "score": result.score,
                "accuracy": result.accuracy,
                "source_rank": result.source_rank,
                "first_name": result.first_name,
                "last_name": result.last_name,
                "questions_attempted": result.questions_attempted,
                "correct": result.correct,
                "yet_to_be_graded": result.yet_to_be_graded,
                "partially_correct": result.partially_correct,
                "incorrect": result.incorrect,
                "ungraded": result.ungraded,
                "unattempted": result.unattempted,
                "time_taken": result.time_taken,
                "reported_points": result.reported_points,
                "total_points": result.total_points,
                "started_at": result.started_at,
                "info": result.info,
                "accommodations": result.accommodations,
            }
            for result in results
        ]

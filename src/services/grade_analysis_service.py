"""Resumen semanal de notas para docentes."""

from __future__ import annotations

from datetime import timedelta
from typing import Callable

from src.repositories.interfaces import UnitOfWork
from src.services.errors import CourseNotFoundError

UnitOfWorkFactory = Callable[[], UnitOfWork]
WEEK_COUNT = 15


class GradeAnalysisError(ValueError):
    """El análisis no puede generarse con los filtros recibidos."""


class GradeAnalysisService:
    def __init__(self, uow_factory: UnitOfWorkFactory):
        self._uow_factory = uow_factory

    def event_details(self, course_id: int, student_id: int, event: str) -> dict:
        with self._uow_factory() as uow:
            course = uow.courses.get(course_id)
            student = next(
                (item for item in uow.students.list_by_course(course_id)
                 if item.id == student_id),
                None,
            )
            if course is None:
                raise CourseNotFoundError(f"Curso {course_id} no encontrado.")
            if student is None:
                raise GradeAnalysisError(
                    "El estudiante no pertenece al curso o no está activo."
                )
            expositions = uow.group_expositions.list_by_course(course_id, limit=1000)
        details = []
        for exposition in expositions:
            if exposition.event != event:
                continue
            member = next(
                (item for item in exposition.members
                 if item.student_id == student_id),
                None,
            )
            if member is None:
                continue
            computed_final = (
                member.final_score
                if member.final_score is not None
                else (
                    float(member.score) + float(exposition.group_score)
                    if member.score is not None
                    else None
                )
            )
            details.append({
                "exposition_id": exposition.id,
                "group_name": exposition.group_name,
                "individual_score": member.score,
                "group_score": exposition.group_score,
                "final_score": computed_final,
                "individual_comment": member.comment,
                "group_comment": exposition.comment,
                "recorded_at": exposition.created_at,
                "event": exposition.event,
            })
        return {
            "course_id": course_id,
            "student_id": student_id,
            "student_name": student.display_name,
            "event": event,
            "total": len(details),
            "expositions": details,
        }

    def weekly_matrix(self, course_id: int, cycle_id: int) -> dict:
        with self._uow_factory() as uow:
            course = uow.courses.get(course_id)
            if course is None:
                raise CourseNotFoundError(f"Curso {course_id} no encontrado.")
            if course.cycle_id != cycle_id:
                raise GradeAnalysisError(
                    "El curso seleccionado no pertenece al ciclo académico indicado."
                )
            cycle = uow.cycles.get(cycle_id)
            if cycle is None:
                raise GradeAnalysisError(
                    "El ciclo académico seleccionado no existe."
                )
            if cycle.starts_on is None:
                raise GradeAnalysisError(
                    "Configura la fecha de inicio del ciclo antes de consultar el análisis."
                )

            start_on = cycle.starts_on
            end_on = start_on + timedelta(days=WEEK_COUNT * 7 - 1)
            students = uow.students.list_by_course(course_id)
            averages = uow.participations.weekly_score_averages(
                course_id, start_on, end_on
            )
            group_averages = uow.group_expositions.weekly_group_score_averages(
                course_id, start_on, end_on
            )
            expositions = uow.group_expositions.list_by_course(course_id, limit=1000)
            group_plans = uow.group_plans.list_by_course(course_id)

        totals: dict[tuple[int, int], tuple[float, int]] = {}
        for student_id, session_date, average, count in averages:
            week = ((session_date - start_on).days // 7) + 1
            if 1 <= week <= WEEK_COUNT:
                key = (student_id, week)
                total, previous_count = totals.get(key, (0.0, 0))
                totals[key] = (total + average * count, previous_count + count)
        group_totals: dict[tuple[int, int], tuple[float, int]] = {}
        for student_id, session_date, average, count in group_averages:
            week = ((session_date - start_on).days // 7) + 1
            if 1 <= week <= WEEK_COUNT:
                key = (student_id, week)
                total, previous_count = group_totals.get(key, (0.0, 0))
                group_totals[key] = (total + average * count, previous_count + count)
        by_student_week = {
            key: total / count for key, (total, count) in totals.items()
        }
        by_student_group_week = {
            key: total / count for key, (total, count) in group_totals.items()
        }
        event_scores: dict[tuple[int, str], float] = {}
        member_group_names: dict[int, str] = {}
        if group_plans:
            current_plan = group_plans[0]
            member_group_names = {
                student_id: group.name
                for group in current_plan.groups
                for student_id in group.student_ids
            }
        for exposition in expositions:
            for member in exposition.members:
                computed_final = (
                    member.final_score
                    if member.final_score is not None
                    else (
                        float(member.score) + float(exposition.group_score)
                        if member.score is not None
                        else None
                    )
                )
                if computed_final is not None:
                    key = (member.student_id, exposition.event)
                    current = event_scores.get(key)
                    event_scores[key] = (
                        float(computed_final)
                        if current is None
                        else max(current, float(computed_final))
                    )
                if not group_plans:
                    member_group_names.setdefault(member.student_id, exposition.group_name)

        weeks = [
            {
                "number": week,
                "label": f"Semana {week}",
                "start_on": start_on + timedelta(days=(week - 1) * 7),
                "end_on": start_on + timedelta(days=week * 7 - 1),
            }
            for week in range(1, WEEK_COUNT + 1)
        ]
        events = [
            "Formulación preliminar del problema",
            "Empatizar",
            "Definir el problema e idear soluciones",
            "Primer versión del prototipo",
            "Segunda versión del prototipo",
            "Tercera versión del prototipo",
            "ExpoLibro",
        ]
        return {
            "course_id": course_id,
            "cycle_id": cycle_id,
            "weeks": weeks,
            "events": events,
            "students": [
                {
                    "student_id": student.id,
                    "external_ref": student.external_ref,
                    "display_name": student.display_name,
                    "averages": [
                        by_student_week.get((student.id, week))
                        for week in range(1, WEEK_COUNT + 1)
                    ],
                    "group_averages": [
                        by_student_group_week.get((student.id, week))
                        for week in range(1, WEEK_COUNT + 1)
                    ],
                    "group_name": member_group_names.get(student.id),
                    "event_scores": [
                        event_scores.get((student.id, event))
                        for event in events
                    ],
                }
                for student in students
            ],
        }

    def weekly_participation_details(
        self, course_id: int, cycle_id: int, student_id: int, week: int
    ) -> dict:
        if not 1 <= week <= WEEK_COUNT:
            raise GradeAnalysisError("La semana debe estar entre 1 y 15.")
        with self._uow_factory() as uow:
            course = uow.courses.get(course_id)
            if course is None:
                raise CourseNotFoundError(f"Curso {course_id} no encontrado.")
            if course.cycle_id != cycle_id:
                raise GradeAnalysisError(
                    "El curso seleccionado no pertenece al ciclo académico indicado."
                )
            cycle = uow.cycles.get(cycle_id)
            if cycle is None or cycle.starts_on is None:
                raise GradeAnalysisError(
                    "Configura la fecha de inicio del ciclo antes de consultar el detalle."
                )
            student = next(
                (item for item in uow.students.list_by_course(course_id)
                 if item.id == student_id),
                None,
            )
            if student is None:
                raise GradeAnalysisError(
                    "El estudiante no pertenece al curso o no está activo."
                )
            start_on = cycle.starts_on + timedelta(days=(week - 1) * 7)
            end_on = start_on + timedelta(days=6)
            details = uow.participations.weekly_details(
                course_id, student_id, start_on, end_on
            )
        return {
            "course_id": course_id,
            "cycle_id": cycle_id,
            "student_id": student_id,
            "student_name": student.display_name,
            "week": week,
            "start_on": start_on,
            "end_on": end_on,
            "total": len(details),
            "participations": [
                {
                    "id": record.id,
                    "session_date": session_date,
                    "occurred_at": occurred_at,
                    "question": record.question,
                    "score": record.score,
                    "comment": record.comment,
                    "present": record.present,
                }
                for record, session_date, occurred_at in details
            ],
        }

    def weekly_group_details(
        self, course_id: int, cycle_id: int, student_id: int, week: int
    ) -> dict:
        if not 1 <= week <= WEEK_COUNT:
            raise GradeAnalysisError("La semana debe estar entre 1 y 15.")
        with self._uow_factory() as uow:
            course = uow.courses.get(course_id)
            if course is None:
                raise CourseNotFoundError(f"Curso {course_id} no encontrado.")
            if course.cycle_id != cycle_id:
                raise GradeAnalysisError(
                    "El curso seleccionado no pertenece al ciclo académico indicado."
                )
            cycle = uow.cycles.get(cycle_id)
            if cycle is None or cycle.starts_on is None:
                raise GradeAnalysisError(
                    "Configura la fecha de inicio del ciclo antes de consultar el detalle."
                )
            student = next(
                (item for item in uow.students.list_by_course(course_id)
                 if item.id == student_id),
                None,
            )
            if student is None:
                raise GradeAnalysisError(
                    "El estudiante no pertenece al curso o no está activo."
                )
            start_on = cycle.starts_on + timedelta(days=(week - 1) * 7)
            end_on = start_on + timedelta(days=6)
            details = uow.group_expositions.weekly_group_details(
                course_id, student_id, start_on, end_on
            )
        return {
            "course_id": course_id,
            "cycle_id": cycle_id,
            "student_id": student_id,
            "student_name": student.display_name,
            "week": week,
            "start_on": start_on,
            "end_on": end_on,
            "total": len(details),
            "expositions": [
                {
                    "id": exposition_id,
                    "group_name": group_name,
                    "group_score": group_score,
                    "comment": comment,
                    "session_date": session_date,
                    "recorded_at": recorded_at,
                    "present": present,
                    "individual_score": individual_score,
                }
                for (
                    exposition_id,
                    group_name,
                    group_score,
                    comment,
                    session_date,
                    recorded_at,
                    present,
                    individual_score,
                ) in details
            ],
        }

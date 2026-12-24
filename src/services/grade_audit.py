"""Historial de cambios de calificación (SEG-10, H-010).

Se engancha al ciclo de vida de la sesión de SQLAlchemy: cada vez que se crea
o se modifica una nota (participación, evaluación, exposición grupal o nota
individual de exposición), se inserta una fila en `grade_audit` DENTRO DE LA
MISMA TRANSACCIÓN. Así quedan cubiertas todas las vías de escritura —incluida
la resolución de una solicitud de revisión— sin depender de que cada
repositorio recuerde registrar el cambio.
"""

from __future__ import annotations

from contextvars import ContextVar
from typing import Optional

from sqlalchemy import event, inspect, select
from sqlalchemy.orm import Session

from src.repositories.sqlalchemy.models import (
    ClassSessionORM,
    CourseEvaluationORM,
    DecisionRunORM,
    GradeAuditORM,
    GroupExpositionMemberScoreORM,
    GroupExpositionORM,
    StudentEvaluationResultORM,
    StudentParticipationORM,
)
from src.services.audit_log import audit

# Usuario autenticado de la petición en curso (lo fija el middleware de la API).
current_actor_id: ContextVar[Optional[int]] = ContextVar("current_actor_id", default=None)

_TRACKED = {
    StudentParticipationORM: ("participacion", ("score", "grade_visible", "voided", "present")),
    StudentEvaluationResultORM: ("evaluacion", ("score", "grade_visible")),
    GroupExpositionORM: ("exposicion_grupal", ("group_score",)),
    GroupExpositionMemberScoreORM: ("exposicion_integrante", ("score", "present")),
}


def _course_id(session: Session, obj) -> Optional[int]:
    if isinstance(obj, StudentParticipationORM):
        return session.execute(
            select(ClassSessionORM.course_id)
            .join(DecisionRunORM, DecisionRunORM.class_session_id == ClassSessionORM.id)
            .where(DecisionRunORM.id == obj.decision_run_id)
        ).scalar_one_or_none()
    if isinstance(obj, StudentEvaluationResultORM):
        return session.execute(
            select(CourseEvaluationORM.course_id).where(CourseEvaluationORM.id == obj.evaluation_id)
        ).scalar_one_or_none()
    if isinstance(obj, GroupExpositionORM):
        return obj.course_id
    if isinstance(obj, GroupExpositionMemberScoreORM):
        return session.execute(
            select(GroupExpositionORM.course_id).where(GroupExpositionORM.id == obj.exposition_id)
        ).scalar_one_or_none()
    return None


def _text(value) -> Optional[str]:
    return None if value is None else str(value)


def _record_grade_changes(session: Session, flush_context) -> None:
    actor = current_actor_id.get()
    rows = []
    for obj in list(session.new) + list(session.dirty):
        tracked = _TRACKED.get(type(obj))
        if tracked is None:
            continue
        entity, fields = tracked
        state = inspect(obj)
        is_new = obj in session.new
        changes = []
        for name in fields:
            history = state.attrs[name].history
            if is_new:
                changes.append((name, None, getattr(obj, name)))
            elif history.has_changes():
                old = history.deleted[0] if history.deleted else None
                new = history.added[0] if history.added else getattr(obj, name)
                if old != new:
                    changes.append((name, old, new))
        if not changes:
            continue
        course_id = _course_id(session, obj)
        student_id = getattr(obj, "student_id", None)
        for name, old, new in changes:
            rows.append(GradeAuditORM(
                entity=entity, entity_id=obj.id, course_id=course_id, student_id=student_id,
                field=name, old_value=_text(old), new_value=_text(new),
                action="alta" if is_new else "cambio", actor_user_id=actor,
            ))
            if name in ("score", "group_score") and not is_new:
                audit("cambio_de_nota", entidad=entity, entidad_id=obj.id, curso_id=course_id,
                      estudiante_id=student_id, anterior=_text(old), nueva=_text(new), usuario_id=actor)
    if rows:
        session.add_all(rows)


def install(session_factory) -> None:
    """Activa el historial para todas las sesiones creadas por la fábrica."""
    event.listen(session_factory, "after_flush", _record_grade_changes)


def history_for_course(session: Session, course_id: int, limit: int = 200) -> list[dict]:
    rows = session.execute(
        select(GradeAuditORM)
        .where(GradeAuditORM.course_id == course_id)
        .order_by(GradeAuditORM.created_at.desc(), GradeAuditORM.id.desc())
        .limit(limit)
    ).scalars().all()
    return [
        {"id": r.id, "entity": r.entity, "entity_id": r.entity_id, "course_id": r.course_id,
         "student_id": r.student_id, "field": r.field, "old_value": r.old_value, "new_value": r.new_value,
         "action": r.action, "actor_user_id": r.actor_user_id, "created_at": r.created_at}
        for r in rows
    ]

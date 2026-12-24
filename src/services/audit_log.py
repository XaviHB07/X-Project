"""Registro de eventos de seguridad (SEG-11, H-009).

Una línea JSON por evento en el registrador `lobo.auditoria`, que sale por la
salida estándar junto al resto del registro de la aplicación. Reglas:

* Nunca se registran contraseñas, tokens ni cookies.
* Los valores que vienen del usuario se serializan como JSON, de modo que un
  salto de línea no puede fabricar una entrada falsa (inyección de registros).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

_LOGGER = logging.getLogger("lobo.auditoria")
# Independiente de LOG_LEVEL: subir el nivel general no debe apagar la auditoría.
_LOGGER.setLevel(logging.INFO)
_FORBIDDEN = {"password", "new_password", "current_password", "token", "cookie", "temporary_password"}


def audit(event: str, **fields: Any) -> None:
    record = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "evento": event}
    for key, value in fields.items():
        if key in _FORBIDDEN or value is None:
            continue
        record[key] = value if isinstance(value, (int, float, bool)) else str(value)[:200]
    _LOGGER.info(json.dumps(record, ensure_ascii=False))

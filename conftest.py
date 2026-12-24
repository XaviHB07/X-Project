"""Conftest de raíz: asegura que `src` sea importable al correr `pytest`
desde cualquier directorio, sin necesitar instalar el proyecto como
paquete (`pip install -e .`) ni configurar `PYTHONPATH` a mano.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Las pruebas usan HTTP sin TLS contra un cliente en memoria: se declaran en
# modo desarrollo. En producción (valor por defecto) la cookie exige HTTPS y
# PUBLIC_BASE_URL es obligatoria. Ver src/settings.py.
os.environ.setdefault("APP_ENV", "development")
# Las pruebas heredadas ingresan con la clave inicial igual al usuario. La
# política por defecto en producción es `random` y se prueba en
# tests/test_seguridad.py.
os.environ.setdefault("TEACHER_INITIAL_PASSWORD", "username")
# Las pruebas heredadas abren muchas sesiones de una misma cuenta con clientes
# distintos; el tope de 5 sesiones por cuenta se prueba en tests/test_seguridad.py.
os.environ.setdefault("SESSION_MAX_PER_USER", "100")
os.environ.setdefault("LOGIN_FAILURE_FLOOR_MS", "0")

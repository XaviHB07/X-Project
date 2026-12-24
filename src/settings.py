"""Configuración de ejecución leída de variables de entorno.

Todos los valores tienen un valor por defecto SEGURO: una instalación que no
defina nada se comporta como producción. Para trabajo local y pruebas se
declara `APP_ENV=development`.
"""

from __future__ import annotations

import os


def _int(name: str, default: int, minimum: int = 0) -> int:
    try:
        return max(minimum, int(os.environ.get(name, default)))
    except (TypeError, ValueError):
        return default


def app_env() -> str:
    return os.environ.get("APP_ENV", "production").strip().lower() or "production"


def is_production() -> bool:
    return app_env() != "development"


def cookie_secure() -> bool:
    """`Secure` siempre en producción. En desarrollo se puede forzar con
    `AUTH_COOKIE_SECURE=true` (HTTPS local)."""
    if is_production():
        return True
    return os.environ.get("AUTH_COOKIE_SECURE", "false").strip().lower() == "true"


def public_base_url() -> str:
    return os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")


def validate_startup() -> None:
    """Se llama al arrancar: en producción no se admite una configuración
    que deje el enlace del QR a merced de cabeceras del cliente."""
    if is_production() and not public_base_url().startswith("https://"):
        raise RuntimeError(
            "PUBLIC_BASE_URL es obligatoria en producción y debe empezar por https:// "
            "(dominio público de la aplicación). Para trabajo local define APP_ENV=development."
        )


# --- Sesiones -----------------------------------------------------------
def session_idle_minutes() -> int:
    return _int("SESSION_IDLE_MINUTES", 60, 1)


def session_max_per_user() -> int:
    return _int("SESSION_MAX_PER_USER", 5, 1)


# --- Contraseñas temporales ---------------------------------------------
def initial_password_policy(role: str) -> str:
    """Contraseña inicial de una cuenta nueva, por rol.

    `username`: igual al usuario, sin vencimiento. `random`: aleatoria y con
    vencimiento. En ambos casos se cambia en el primer ingreso.

    Estudiantes: `username` por defecto. Es el comportamiento original (clave =
    código), conservado por decisión del responsable del equipo. Docentes:
    `random`, porque su cuenta permite modificar calificaciones.
    """
    name, default = (
        ("STUDENT_INITIAL_PASSWORD", "username") if role == "estudiante"
        else ("TEACHER_INITIAL_PASSWORD", "random")
    )
    value = os.environ.get(name, default).strip().lower()
    return value if value in ("random", "username") else default


def temp_password_hours() -> int:
    return _int("TEMP_PASSWORD_HOURS", 72, 1)


# --- Límites de frecuencia ----------------------------------------------
def login_failure_floor_ms() -> int:
    """Duración mínima de un ingreso fallido. Iguala los tiempos de una cuenta
    inexistente, una con el hash antiguo y una con el nuevo."""
    return _int("LOGIN_FAILURE_FLOOR_MS", 400, 0)


def login_max_failures() -> int:
    return _int("LOGIN_MAX_FAILURES", 5, 1)


def login_window_minutes() -> int:
    return _int("LOGIN_WINDOW_MINUTES", 15, 1)


def login_ip_max_failures() -> int:
    return _int("LOGIN_IP_MAX_FAILURES", 100, 1)


def trusted_proxy_hops() -> int:
    """Cuántos proxies del hosting añaden su entrada a `X-Forwarded-For`."""
    return _int("TRUSTED_PROXY_HOPS", 0, 0)


def client_ip_header() -> str:
    """Cabecera en la que el proxy informa la dirección del cliente, p. ej.
    `CF-Connecting-IP` con Cloudflare. Usar SOLO si no se puede llegar a la
    aplicación sin pasar por ese proxy (como ocurre con un túnel)."""
    return os.environ.get("CLIENT_IP_HEADER", "").strip().lower()


def join_attempts_per_minute() -> int:
    return _int("JOIN_ATTEMPTS_PER_MINUTE", 10, 1)


# --- Recursos -----------------------------------------------------------
def hash_concurrency() -> int:
    return _int("HASH_CONCURRENCY", 2, 1)


def max_body_bytes() -> int:
    return _int("MAX_BODY_BYTES", 64 * 1024, 1024)


def max_upload_bytes() -> int:
    return _int("MAX_UPLOAD_BYTES", 12 * 1024 * 1024, 1024)


def materials_quota_bytes() -> int:
    return _int("MATERIALS_QUOTA_MB", 100, 1) * 1024 * 1024


def auth_cache_seconds() -> int:
    return _int("AUTH_CACHE_SECONDS", 30, 0)


def db_pool_settings() -> dict:
    return {
        "pool_size": _int("DB_POOL_SIZE", 5, 1),
        "max_overflow": _int("DB_MAX_OVERFLOW", 5, 0),
        "pool_timeout": _int("DB_POOL_TIMEOUT", 10, 1),
        "pool_recycle": _int("DB_POOL_RECYCLE", 300, 30),
        "pool_pre_ping": True,
    }

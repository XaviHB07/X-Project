"""Capa única de seguridad HTTP de la aplicación.

Es un middleware ASGI puro: hace en un solo paso lo que antes requería varios
`@app.middleware("http")`, cada uno con su propio costo por petición (REN-01).

Orden: rechazos tempranos -> autenticación -> ruta -> cabeceras de respuesta.
"""

from __future__ import annotations

import re
from typing import Optional

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

from src import settings
from src.services.audit_log import audit
from src.services.grade_audit import current_actor_id

PUBLIC_PATHS = {"/", "/health", "/ready", "/auth/login", "/auth/logout"}
PENDING_PASSWORD_PATHS = {"/auth/me", "/auth/change-password", "/auth/logout"}
_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_UPLOAD_PATH = re.compile(
    r"/materials(/\d+)?$|/students/import$|/wayground-activities/\d+/(preview|results)$"
)
_BIG_INT = re.compile(r"/(\d{10,})(?=/|$)")
_MAX_ID = 2_147_483_647

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; font-src 'self'; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(self), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def client_ip(request: Request) -> str:
    """Dirección del cliente para el límite de intentos.

    `X-Forwarded-For` la puede escribir el propio cliente: solo son fiables
    las posiciones que añaden los proxies del hosting, que van al FINAL. Se
    toma la número `TRUSTED_PROXY_HOPS` contando desde la derecha; con 0 (por
    defecto) la cabecera se ignora. Si el hosting ofrece una cabecera propia
    (`CLIENT_IP_HEADER`, p. ej. `CF-Connecting-IP`), tiene prioridad.
    """
    header = settings.client_ip_header()
    if header:
        value = request.headers.get(header, "").split(",")[0].strip()
        if value:
            return value[:64]
    hops = settings.trusted_proxy_hops()
    if hops > 0:
        chain = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(chain) >= hops:
            return chain[-hops][:64]
    return request.client.host if request.client else "desconocida"


def apply_security_headers(headers: MutableHeaders, path: str) -> None:
    for name, value in SECURITY_HEADERS.items():
        headers.setdefault(name, value)
    if settings.is_production():
        headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if path == "/" or path.startswith("/assets/"):
        # La interfaz no contiene datos: se revalida con ETag en cada visita.
        headers["Cache-Control"] = "no-cache, must-revalidate, max-age=0"
    else:
        headers.setdefault("Cache-Control", "no-store")


def _body_limit(path: str) -> int:
    return settings.max_upload_bytes() if _UPLOAD_PATH.search(path) else settings.max_body_bytes()


def _limited(receive, limit: int):
    """Cuenta el cuerpo de una petición sin Content-Length mientras llega.

    Un proxy puede reenviar en partes ("chunked") una petición que el navegador
    envió completa; Cloudflare lo hace a veces con los POST sin contenido."""
    total = 0

    async def counted():
        nonlocal total
        message = await receive()
        total += len(message.get("body", b""))
        if total > limit:
            raise HTTPException(413, "La petición supera el tamaño máximo permitido.")
        return message

    return counted


def _early_rejection(request: Request) -> Optional[tuple[int, str]]:
    path = request.url.path
    for match in _BIG_INT.finditer(path):
        if int(match.group(1)) > _MAX_ID:
            return 422, "Identificador fuera de rango."
    if request.method not in _WRITE_METHODS:
        return None
    # SEG-12 (H-022): segunda barrera frente a CSRF.
    if request.headers.get("sec-fetch-site", "").lower() in ("cross-site", "same-site"):
        return 403, "Petición rechazada: proviene de otro sitio."
    origin = request.headers.get("origin")
    if origin:
        if settings.is_production():
            allowed = {settings.public_base_url()}
        else:
            host = request.headers.get("host", "")
            allowed = {f"http://{host}", f"https://{host}"}
        if origin.rstrip("/") not in allowed:
            return 403, "Petición rechazada: proviene de otro origen."
    # SEG-09 (H-032): tamaño máximo, antes de leer el cuerpo.
    limit = _body_limit(path)
    length = request.headers.get("content-length")
    if length is None:
        return None    # sin longitud declarada: se cuenta al recibirlo (_limited)
    if not length.isdigit():
        return 400, "Content-Length no válido."
    if int(length) > limit:
        return 413, "La petición supera el tamaño máximo permitido."
    return None


class SecurityMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        path = request.url.path
        user = None

        async def send_secure(message):
            if message["type"] == "http.response.start":
                apply_security_headers(MutableHeaders(scope=message), path)
                if message["status"] == 403 and user is not None:
                    audit("acceso_denegado", usuario_id=user.id, rol=user.role,
                          metodo=request.method, ruta=path, ip=client_ip(request))
            await send(message)

        async def reject(code: int, detail: str):
            await JSONResponse({"detail": detail}, status_code=code)(scope, receive, send_secure)

        rejection = _early_rejection(request)
        if rejection is not None:
            await reject(*rejection)
            return

        context = getattr(scope["app"].state, "app_context", None)
        if context is not None and path not in PUBLIC_PATHS and not path.startswith("/assets/"):
            token = request.cookies.get("aula_session")
            # La mayoría de las peticiones se resuelven desde la caché; si hay
            # que consultar la base, se hace fuera del bucle de eventos.
            user = context.auth_service.cached_user(token)
            if user is None and token:
                user = await run_in_threadpool(context.auth_service.user_for_token, token)
            if user is None:
                await reject(401, "Inicia sesión para continuar.")
                return
            request.state.authenticated_user = user
            if user.must_change_password and path not in PENDING_PASSWORD_PATHS:
                await reject(403, "Debes configurar una contraseña nueva antes de continuar.")
                return
        if request.method in _WRITE_METHODS and "content-length" not in request.headers:
            receive = _limited(receive, _body_limit(path))
        # SEG-10: autor de los cambios de nota de esta petición.
        reset = current_actor_id.set(user.id if user is not None else None)
        try:
            await self.app(scope, receive, send_secure)
        finally:
            current_actor_id.reset(reset)

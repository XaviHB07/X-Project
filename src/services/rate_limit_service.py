"""Límites de frecuencia respaldados por la base de datos (SEG-02, H-004, H-028).

Solo se cuentan los FALLOS, de modo que una clase completa que ingresa con
sus claves correctas desde la misma dirección IP no consume ningún cupo.

Capas para el inicio de sesión
------------------------------
1. (usuario, dirección IP): `LOGIN_MAX_FAILURES` fallos en la ventana producen
   una espera creciente (1, 2, 4… minutos, con tope en la ventana). Es una
   espera, no un bloqueo indefinido.
2. Dispositivo de confianza: tras un ingreso correcto el navegador recibe la
   cookie `aula_device`. Los intentos que la presentan se cuentan aparte, por
   dispositivo. Así, quien ya usó su cuenta en su equipo puede seguir
   entrando aunque un tercero esté fallando claves contra su usuario
   (protección contra el bloqueo malicioso; patrón «device cookies» de OWASP).
3. Usuario, global: diez veces el umbral, sumando todas las direcciones,
   frena un ataque distribuido contra una cuenta (solo a clientes sin
   dispositivo de confianza).
4. Dirección IP: `LOGIN_IP_MAX_FAILURES` fallos en la ventana. Alto a
   propósito, porque una clase puede compartir la IP de la universidad.

La comprobación ocurre ANTES de calcular el hash de la contraseña, para que
los intentos bloqueados no consuman CPU.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from src import settings
from src.repositories.sqlalchemy.models import AuthAttemptORM

SessionFactory = Callable[[], Session]


class RateLimitedError(Exception):
    def __init__(self, retry_after: int, scope: str):
        super().__init__(scope)
        self.retry_after = max(1, int(retry_after))
        self.scope = scope


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


class RateLimitService:
    def __init__(self, session_factory: SessionFactory,
                 clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self._session_factory = session_factory
        self._clock = clock

    # ------------------------------------------------------------------
    def _stats(self, session: Session, scope: str, key: str, since: datetime):
        count, last = session.execute(
            select(func.count(AuthAttemptORM.id), func.max(AuthAttemptORM.created_at)).where(
                AuthAttemptORM.scope == scope, AuthAttemptORM.key == key,
                AuthAttemptORM.created_at >= since,
            )
        ).one()
        return int(count or 0), (_utc(last) if last is not None else None)

    def _backoff(self, count: int, last: Optional[datetime], threshold: int, window_s: int, scope: str) -> None:
        if count < threshold or last is None:
            return
        delay = min(60 * (2 ** min(count - threshold, 10)), window_s)
        remaining = (last + timedelta(seconds=delay) - self._clock()).total_seconds()
        if remaining > 0:
            raise RateLimitedError(remaining, scope)

    # ------------------------------------------------------------------
    @staticmethod
    def login_keys(username: str, ip: str, device_id: Optional[str]) -> list[tuple[str, str]]:
        user = (username or "").strip().lower()[:120]
        ip = (ip or "desconocida")[:64]
        if device_id:
            return [("device", f"{user}|{device_id}")]
        return [("user_ip", f"{user}|{ip}"), ("user", user), ("ip", ip)]

    def check_login(self, username: str, ip: str, device_id: Optional[str]) -> None:
        """Lanza `RateLimitedError` si el intento debe esperar."""
        window = settings.login_window_minutes() * 60
        since = self._clock() - timedelta(seconds=window)
        limits = {"device": settings.login_max_failures(), "user_ip": settings.login_max_failures(),
                  "user": settings.login_max_failures() * 10, "ip": settings.login_ip_max_failures()}
        with self._session_factory() as session:
            for scope, key in self.login_keys(username, ip, device_id):
                count, last = self._stats(session, scope, key, since)
                self._backoff(count, last, limits[scope], window, scope)

    def record_login_failure(self, username: str, ip: str, device_id: Optional[str]) -> None:
        with self._session_factory() as session:
            now = self._clock()
            for scope, key in self.login_keys(username, ip, device_id):
                session.add(AuthAttemptORM(scope=scope, key=key, created_at=now))
            session.commit()

    def clear_login_failures(self, username: str, ip: str, device_id: Optional[str]) -> None:
        """Tras un ingreso correcto se olvidan los fallos de ese usuario desde
        esa dirección o dispositivo (no los de la dirección IP en general)."""
        with self._session_factory() as session:
            for scope, key in self.login_keys(username, ip, device_id):
                if scope in ("user_ip", "device"):
                    session.execute(delete(AuthAttemptORM).where(
                        AuthAttemptORM.scope == scope, AuthAttemptORM.key == key))
            # Limpieza oportunista de eventos antiguos.
            session.execute(delete(AuthAttemptORM).where(
                AuthAttemptORM.created_at < self._clock() - timedelta(hours=24)))
            session.commit()

    # ------------------------------------------------------------------
    def hit(self, scope: str, key: str, limit: int, window_seconds: int, *, record: bool = True) -> None:
        """Límite simple: como máximo `limit` eventos por ventana. Si
        `record` es falso solo comprueba (el fallo se registra aparte)."""
        since = self._clock() - timedelta(seconds=window_seconds)
        with self._session_factory() as session:
            count, last = self._stats(session, scope, str(key)[:200], since)
            if count >= limit and last is not None:
                raise RateLimitedError((last + timedelta(seconds=window_seconds) - self._clock()).total_seconds(), scope)
            if record:
                session.add(AuthAttemptORM(scope=scope, key=str(key)[:200], created_at=self._clock()))
                session.commit()

    def record(self, scope: str, key: str) -> None:
        with self._session_factory() as session:
            session.add(AuthAttemptORM(scope=scope, key=str(key)[:200], created_at=self._clock()))
            session.commit()

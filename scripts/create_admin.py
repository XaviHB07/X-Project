#!/usr/bin/env python3
"""Crea un segundo Administrador o restablece la clave de uno (SEG-14, H-029).

Uso (en el servidor, con DATABASE_URL definida):  python scripts/create_admin.py <usuario>
La contraseña se pide por teclado; nunca por argumentos.
"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, select  # noqa: E402

from src.repositories.sqlalchemy.models import AuthSessionORM, RoleORM, UserORM  # noqa: E402
from src.repositories.sqlalchemy.unit_of_work import build_session_factory  # noqa: E402
from src.services.auth_service import ROLE_ADMIN, hash_password  # noqa: E402
from src.services.bootstrap import load_config  # noqa: E402


def set_admin(factory, username: str, password: str) -> str:
    with factory() as session:
        role_id = session.execute(select(RoleORM.id).where(RoleORM.name == ROLE_ADMIN)).scalar_one()
        user = session.execute(select(UserORM).where(UserORM.username == username)).scalar_one_or_none()
        if user is not None and user.role_id != role_id:
            raise SystemExit("Ese usuario existe y no es Administrador: elige otro nombre.")
        action = "restablecida"
        if user is None:
            user, action = UserORM(username=username, full_name="Administrador", role_id=role_id), "creada"
            session.add(user)
        user.password_hash, user.active = hash_password(password), True
        user.must_change_password, user.temp_password_expires_at = False, None
        session.flush()
        session.execute(delete(AuthSessionORM).where(AuthSessionORM.user_id == user.id))
        session.commit()
        return action


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        raise SystemExit(__doc__)
    secret = getpass.getpass("Contraseña nueva (mínimo 8 caracteres): ")
    if secret != getpass.getpass("Repite la contraseña: "):
        raise SystemExit("No coinciden.")
    print("Cuenta", set_admin(build_session_factory(load_config().database_url), sys.argv[1].strip(), secret))

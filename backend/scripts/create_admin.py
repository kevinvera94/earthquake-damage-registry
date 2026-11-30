"""Crea el Administrador inicial (RF-01-06, AUTH §3). Idempotente: se puede correr varias veces.

Uso, desde `backend/` y con `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`, `SUPABASE_URL`,
`SUPABASE_SERVICE_ROLE_KEY` y `DATABASE_URL` en el entorno o en `backend/.env`:

    python -m scripts.create_admin

1. Si ya hay un perfil con ese correo, no hace nada
2. Si no, busca el usuario en Supabase Auth y, si tampoco existe, lo crea con el correo ya
   confirmado (puede iniciar sesión de inmediato, RF-01-04 CA-2)
3. Inserta el perfil con rol Administrador y el mismo `id`. Si el insert falla y el usuario de
   Auth lo creó este script, lo borra (compensación, AUTH §3)

Sin credenciales en el código (RF-01-06 CA-1). Nunca imprime la contraseña ni la llave.
"""

import sys
import urllib.error

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.enums import UserRole
from app.errors import DomainError
from app.models import Profile
from app.supabase_admin import AdminApi, SupabaseAdminApi, SupabaseError


def ensure_admin(
    db: Session, api: AdminApi, email: str, password: str, full_name: str
) -> tuple[Profile, bool]:
    """Devuelve el perfil del administrador y si lo creó en esta ejecución."""
    email = email.strip().lower()
    # Sin distinguir mayúsculas: un perfil guardado como "Admin@..." también cuenta
    existing = db.scalar(select(Profile).where(func.lower(Profile.email) == email))
    if existing is not None:
        return existing, False

    user_id = api.find_user_id(email)
    created_in_auth = user_id is None
    if user_id is None:
        user_id = api.create_user(email, password)

    profile = Profile(id=user_id, email=email, full_name=full_name.strip(), role=UserRole.ADMIN)
    try:
        db.add(profile)
        db.commit()
    except Exception:
        db.rollback()
        if created_in_auth:
            try:
                api.delete_user(user_id)
            except Exception:
                # No ocultar el error original: avisar que el usuario quedó huérfano en Auth
                print(
                    f"No se pudo borrar el usuario {user_id} de Supabase Auth: bórrelo a mano.",
                    file=sys.stderr,
                )
        raise
    return profile, True


def main() -> int:
    missing = [
        name
        for name, value in (
            ("ADMIN_EMAIL", settings.admin_email),
            ("ADMIN_PASSWORD", settings.admin_password),
            ("ADMIN_NAME", settings.admin_name),
            ("SUPABASE_SERVICE_ROLE_KEY", settings.supabase_service_role_key),
        )
        if not value
    ]
    if missing:
        print(f"Faltan variables de entorno: {', '.join(missing)}", file=sys.stderr)
        return 1

    api = SupabaseAdminApi(settings.supabase_url, settings.supabase_service_role_key)
    try:
        with SessionLocal() as db:
            profile, created = ensure_admin(
                db, api, settings.admin_email, settings.admin_password, settings.admin_name
            )
            # Se leen antes de cerrar la sesión: después del commit los atributos expiran y un
            # perfil fuera de la sesión ya no se puede recargar (DetachedInstanceError)
            email, user_id, role, is_active = (
                profile.email,
                profile.id,
                profile.role,
                profile.is_active,
            )
    except DomainError as exc:
        # Rechazo conocido de Supabase, ya traducido (p. ej. contraseña débil)
        print(exc.detail, file=sys.stderr)
        return 1
    except SupabaseError as exc:
        # El mensaje trae el código y el cuerpo con el motivo de Supabase; no trae secretos
        print(exc, file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"No fue posible conectar con Supabase: {exc.reason}", file=sys.stderr)
        return 1
    except SQLAlchemyError as exc:
        # Sin la URL ni los parámetros: solo el tipo de error y su causa en la BD
        print(f"Error de base de datos ({type(exc).__name__}): {exc.orig or exc}", file=sys.stderr)
        return 1

    if created:
        print(f"Administrador creado: {email} ({user_id})")
        return 0
    if role != UserRole.ADMIN or not is_active:
        print(
            f"El correo {email} ya tiene un perfil que no es un administrador activo "
            f"(rol {role}, activo: {is_active}). No se cambió nada.",
            file=sys.stderr,
        )
        return 1
    print(f"Ya existía el administrador {email}. Sin cambios.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

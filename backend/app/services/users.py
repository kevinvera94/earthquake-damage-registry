"""Servicio: Gestión de usuarios, solo Administrador (RF-01-04, RF-01-05).

Cada usuario vive en dos lugares: Supabase Auth (credenciales) y `profiles` (nombre, rol y
estado). Las operaciones mantienen los dos de acuerdo y, si un paso falla, deshacen el otro
(AUTH §3).
"""

import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import BusinessRuleError, ConflictError, NotFoundError
from app.models import Profile
from app.schemas.users import UserCreate, UserUpdate
from app.supabase_admin import AdminApi

logger = logging.getLogger(__name__)

# Nombre que PostgreSQL da a UNIQUE (email) en la migración 0001 (RF-01-04 CA-1)
_EMAIL_CONSTRAINT = "profiles_email_key"
_DUPLICATE_EMAIL = "Ya existe un usuario con ese correo."


def list_users(db: Session) -> list[Profile]:
    """RF-01-05 CA-1: todos los usuarios, activos e inactivos, por nombre."""
    return list(db.scalars(select(Profile).order_by(Profile.full_name, Profile.email)))


def create_user(db: Session, api: AdminApi, data: UserCreate) -> Profile:
    """RF-01-04: crea el usuario en Supabase Auth y su perfil con el mismo `id`. Si el perfil no
    se puede guardar, borra el usuario de Auth (compensación) para no dejarlo huérfano."""
    # Sin distinguir mayúsculas, como `create_admin.py`: un perfil antiguo "Ana@..." también cuenta
    if db.scalar(select(Profile.id).where(func.lower(Profile.email) == data.email)) is not None:
        raise ConflictError(_DUPLICATE_EMAIL)

    user_id = api.create_user(data.email, data.password)
    profile = Profile(id=user_id, full_name=data.full_name, email=data.email, role=data.role)
    try:
        # Savepoint, como la unidad de trabajo de la referencia (CODING-STANDARDS §1.2)
        with db.begin_nested():
            db.add(profile)
    except Exception as exc:
        _delete_auth_user(api, user_id)
        constraint = getattr(
            getattr(getattr(exc, "orig", None), "diag", None), "constraint_name", None
        )
        if isinstance(exc, IntegrityError) and constraint == _EMAIL_CONSTRAINT:
            # Otro administrador lo creó al mismo tiempo
            raise ConflictError(_DUPLICATE_EMAIL) from exc
        raise
    db.commit()
    db.refresh(profile)
    return profile


def _delete_auth_user(api: AdminApi, user_id: uuid.UUID) -> None:
    """Compensación: si tampoco se puede borrar, se registra el id para borrarlo a mano, sin
    ocultar el error original."""
    try:
        api.delete_user(user_id)
    except Exception:
        logger.exception(
            "No se pudo borrar el usuario %s de Supabase Auth: bórrelo a mano.", user_id
        )


def set_user_active(
    db: Session, api: AdminApi, user_id: uuid.UUID, data: UserUpdate, current_user: Profile
) -> Profile:
    """RF-01-05 CA-2: desactiva o reactiva. El perfil inactivo ya recibe 403 en el backend; el
    bloqueo en Supabase impide además iniciar sesión (RF-01-01 CA-3). Los usuarios no se borran:
    sus inspecciones conservan el nombre del inspector (CA-3)."""
    if user_id == current_user.id and not data.is_active:
        raise BusinessRuleError("No puede desactivar su propio usuario.")
    profile = db.get(Profile, user_id)
    if profile is None:
        raise NotFoundError("El usuario no existe.")
    if profile.is_active == data.is_active:
        return profile

    # Si Supabase falla, el savepoint deshace el cambio del perfil: los dos quedan como estaban
    with db.begin_nested():
        profile.is_active = data.is_active
        db.flush()
        api.set_banned(user_id, banned=not data.is_active)
    db.commit()
    db.refresh(profile)
    return profile

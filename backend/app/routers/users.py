"""Router: Gestión de usuarios, solo Administrador (RF-01-04, RF-01-05)."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.db import get_db
from app.models import Profile
from app.schemas.users import UserCreate, UserOut, UserUpdate
from app.services import users as users_service
from app.supabase_admin import AdminApi, get_supabase_admin

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserOut], status_code=status.HTTP_200_OK)
def list_users(
    db: Session = Depends(get_db),
    admin: Profile = Depends(require_admin),
) -> list[Profile]:
    """RF-01-05 CA-1: lista de usuarios con nombre, correo, rol y estado."""
    return users_service.list_users(db)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    data: UserCreate,
    db: Session = Depends(get_db),
    admin: Profile = Depends(require_admin),
    api: AdminApi = Depends(get_supabase_admin),
) -> Profile:
    """RF-01-04: crea un usuario que puede iniciar sesión de inmediato."""
    return users_service.create_user(db, api, data)


@router.patch("/{user_id}", response_model=UserOut, status_code=status.HTTP_200_OK)
def update_user(
    user_id: uuid.UUID,
    data: UserUpdate,
    db: Session = Depends(get_db),
    admin: Profile = Depends(require_admin),
    api: AdminApi = Depends(get_supabase_admin),
) -> Profile:
    """RF-01-05 CA-2: desactiva o reactiva un usuario; no el propio."""
    return users_service.set_user_active(db, api, user_id, data, admin)

"""Router: Perfil del usuario autenticado (RF-01-01)."""

from fastapi import APIRouter, Depends, status

from app.auth import get_current_user
from app.models import Profile
from app.schemas.me import MeOut

router = APIRouter(prefix="/api/me", tags=["me"])


@router.get("", response_model=MeOut, status_code=status.HTTP_200_OK)
def read_me(user: Profile = Depends(get_current_user)) -> Profile:
    """RF-01-01: perfil del usuario del token. El frontend lo pide al iniciar sesión; un 403
    significa usuario desactivado y cierra la sesión (AUTH §4)."""
    return user

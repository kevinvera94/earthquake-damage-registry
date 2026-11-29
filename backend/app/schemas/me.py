"""Schemas: Perfil del usuario autenticado (RF-01-01)."""

import uuid

from pydantic import BaseModel, ConfigDict

from app.enums import UserRole


class MeOut(BaseModel):
    """Perfil del usuario de la sesión. El frontend oculta las opciones de admin según `role`;
    la protección real es el 403 del backend (AUTH §4)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str
    role: UserRole

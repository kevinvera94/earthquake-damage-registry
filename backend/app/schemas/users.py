"""Schemas: Gestión de usuarios, solo Administrador (RF-01-04, RF-01-05)."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.enums import UserRole

# Texto obligatorio: sin espacios sobrantes y no vacío
RequiredText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
# Correo con forma válida, guardado en minúsculas: la unicidad no distingue mayúsculas (CA-1)
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    ),
]
# Mínimo del mockup para la contraseña inicial (igual en el frontend, T-13b); 72 es el máximo
# que admite bcrypt
Password = Annotated[str, Field(min_length=8, max_length=72)]


class UserCreate(BaseModel):
    """RF-01-04: usuario nuevo con su contraseña inicial (API §3.3)."""

    model_config = ConfigDict(extra="forbid")

    full_name: RequiredText
    email: Email
    role: UserRole
    password: Password


class UserUpdate(BaseModel):
    """RF-01-05 CA-2: desactivar o reactivar. El rol no se cambia (MOD-01, fuera de alcance)."""

    model_config = ConfigDict(extra="forbid")

    is_active: bool


class UserOut(BaseModel):
    """RF-01-05 CA-1: usuario de la lista, con su estado. Nunca incluye la contraseña."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime

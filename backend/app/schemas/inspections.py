"""Schemas: Inspecciones de una edificación (RF-02-04, RF-02-05)."""

import uuid
from datetime import datetime, timezone
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, field_validator

from app.enums import Sticker
from app.services.inspection_rules import check_inspected_at

# Observaciones opcionales: sin espacios sobrantes; en blanco equivale a no enviarlas
Notes = Annotated[str, StringConstraints(strip_whitespace=True)]


class InspectionCreate(BaseModel):
    """RF-02-04: inspección nueva. Campos desconocidos → 422: el inspector es el usuario del
    token y no se elige (CA-1, RN-04); la edificación va en la ruta.

    `inspected_at` exige zona horaria (CODING-STANDARDS §1.1): una fecha sin ella → 422."""

    model_config = ConfigDict(extra="forbid")

    inspected_at: AwareDatetime
    sticker: Sticker
    notes: Notes | None = None

    @field_validator("inspected_at")
    @classmethod
    def _inspected_at_in_range(cls, inspected_at: datetime) -> datetime:
        """RF-02-04 CA-2: ni anterior al sismo ni futura."""
        return check_inspected_at(inspected_at, datetime.now(timezone.utc))

    @field_validator("notes")
    @classmethod
    def _blank_notes_are_none(cls, notes: str | None) -> str | None:
        return notes or None


class InspectorOut(BaseModel):
    """Usuario que registró la inspección (RN-04). Solo lo que muestra el historial."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str


class InspectionOut(BaseModel):
    """RF-02-05 CA-3: inspección del historial con fecha, inspector, color y observaciones."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    building_id: uuid.UUID
    inspected_at: datetime
    sticker: Sticker
    notes: str | None
    inspector: InspectorOut
    created_at: datetime

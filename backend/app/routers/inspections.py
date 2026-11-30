"""Router: Inspecciones de una edificación (RF-02-04, RF-02-05)."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import Inspection, Profile
from app.schemas.inspections import InspectionCreate, InspectionOut
from app.services import inspections as inspections_service

# Prefijo "/api": la ruta es /api/buildings/{id}/inspections (API §2)
router = APIRouter(prefix="/api", tags=["inspections"])


@router.post(
    "/buildings/{building_id}/inspections",
    response_model=InspectionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_inspection(
    building_id: uuid.UUID,
    data: InspectionCreate,
    db: Session = Depends(get_db),
    user: Profile = Depends(get_current_user),
) -> Inspection:
    """RF-02-04: registra una inspección de la edificación; el inspector es el usuario del token."""
    return inspections_service.create_inspection(db, building_id, data, user)

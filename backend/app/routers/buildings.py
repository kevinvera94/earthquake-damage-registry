"""Router: Edificaciones: búsqueda, registro, edición, consulta y PDF (MOD-02, MOD-04)."""

import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app import pdf
from app.auth import get_current_user
from app.db import get_db
from app.models import Building, Profile
from app.schemas.buildings import (
    BuildingCreate,
    BuildingDetailOut,
    BuildingFilters,
    BuildingListItem,
    BuildingOut,
    BuildingUpdate,
)
from app.schemas.common import Page
from app.services import buildings as buildings_service

router = APIRouter(prefix="/api/buildings", tags=["buildings"])


@router.get("", response_model=Page[BuildingListItem], status_code=status.HTTP_200_OK)
def search_buildings(
    filters: Annotated[BuildingFilters, Query()],
    db: Session = Depends(get_db),
    user: Profile = Depends(get_current_user),
) -> Page[BuildingListItem]:
    """RF-04-01 y RF-04-02: consulta con filtros combinables, paginada y con conteo total."""
    return buildings_service.search_buildings(db, filters)


@router.post("", response_model=BuildingOut, status_code=status.HTTP_201_CREATED)
def create_building(
    data: BuildingCreate,
    db: Session = Depends(get_db),
    user: Profile = Depends(get_current_user),
) -> Building:
    """RF-02-02: crea una edificación."""
    return buildings_service.create_building(db, data)


# Va antes de /{building_id} para que "lookup" no se lea como un id
@router.get("/lookup", response_model=BuildingOut, status_code=status.HTTP_200_OK)
def lookup_building(
    cadastral_code: str = Query(min_length=1),
    db: Session = Depends(get_db),
    user: Profile = Depends(get_current_user),
) -> Building:
    """RF-02-01: busca una edificación por código catastral exacto; 404 si no existe."""
    return buildings_service.get_building_by_cadastral_code(db, cadastral_code)


@router.get("/{building_id}", response_model=BuildingDetailOut, status_code=status.HTTP_200_OK)
def get_building(
    building_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: Profile = Depends(get_current_user),
) -> Building:
    """RF-04-03: ficha de la edificación con su historial de inspecciones."""
    return buildings_service.get_building_detail(db, building_id)


@router.patch("/{building_id}", response_model=BuildingOut, status_code=status.HTTP_200_OK)
def update_building(
    building_id: uuid.UUID,
    data: BuildingUpdate,
    db: Session = Depends(get_db),
    user: Profile = Depends(get_current_user),
) -> Building:
    """RF-02-03: edita una edificación (sin código catastral ni sticker)."""
    return buildings_service.update_building(db, building_id, data)


@router.get(
    "/{building_id}/pdf",
    response_class=Response,
    status_code=status.HTTP_200_OK,
    responses={200: {"content": {"application/pdf": {}}, "description": "PDF de la ficha"}},
)
def export_building_pdf(
    building_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: Profile = Depends(get_current_user),
) -> Response:
    """RF-04-04: descarga el PDF de la ficha de la edificación (RN-11)."""
    filename, content = pdf.build_building_pdf(db, building_id, user, datetime.now(timezone.utc))
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

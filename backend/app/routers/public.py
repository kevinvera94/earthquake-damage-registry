"""Router: Área pública: cifras agregadas sin datos personales (MOD-05)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.public import PublicStats
from app.services import public as public_service

router = APIRouter(prefix="/api/public", tags=["public"])


@router.get("/stats", response_model=PublicStats)
def get_stats(db: Session = Depends(get_db)) -> PublicStats:
    """RF-05-01 y RF-05-02: cifras agregadas, sin token (AUTH §4, RN-09)."""
    return public_service.get_public_stats(db)

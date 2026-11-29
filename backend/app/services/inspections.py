"""Servicio: Inspecciones de una edificación (RF-02-04, RF-02-05)."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models import Building, Inspection, Profile
from app.schemas.inspections import InspectionCreate
from app.services.inspection_rules import replaces_current_sticker

# Nombres que PostgreSQL da a las FK de `inspections` en la migración 0001. La edificación está
# bloqueada mientras se inserta, así que en la práctica solo puede faltar el perfil del usuario
_MISSING_REFERENCE_MESSAGES = {
    "inspections_building_id_fkey": "La edificación no existe.",
    "inspections_inspector_id_fkey": "El usuario de la sesión no tiene un perfil registrado.",
}


def _get_building_for_update(db: Session, building_id: uuid.UUID) -> Building:
    """Lee la edificación bloqueando su fila (`FOR UPDATE`) hasta el `commit`. Dos inspecciones
    simultáneas de la misma edificación se registran una tras otra, y cada una compara su fecha
    con el `last_inspection_at` vigente, no con uno leído antes de la otra (RN-02)."""
    building = db.scalar(
        select(Building)
        .where(Building.id == building_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if building is None:
        raise NotFoundError("La edificación no existe.")
    return building


@contextmanager
def _unit_of_work(db: Session) -> Iterator[None]:
    """Unidad de trabajo (CODING-STANDARDS §1.2). La inspección y el sticker vigente van en el
    mismo *savepoint* (DATA-MODEL §4.1): se guardan los dos o ninguno. Una referencia rota se
    traduce a `NotFoundError`."""
    try:
        with db.begin_nested():
            yield
    except IntegrityError as exc:
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint in _MISSING_REFERENCE_MESSAGES:
            raise NotFoundError(_MISSING_REFERENCE_MESSAGES[constraint]) from exc
        raise
    db.commit()


def create_inspection(
    db: Session, building_id: uuid.UUID, data: InspectionCreate, user: Profile
) -> Inspection:
    """RF-02-04: registra la inspección con el usuario autenticado como inspector (CA-1, RN-04) y,
    si es la más reciente, actualiza el sticker vigente en la misma transacción (RN-02, RN-03,
    DATA-MODEL §4.1). La anterior queda en el historial: las inspecciones no se editan."""
    building = _get_building_for_update(db, building_id)
    inspection = Inspection(building_id=building.id, inspector_id=user.id, **data.model_dump())
    with _unit_of_work(db):
        db.add(inspection)
        if replaces_current_sticker(inspection.inspected_at, building.last_inspection_at):
            building.current_sticker = inspection.sticker
            building.last_inspection_at = inspection.inspected_at
    db.refresh(inspection)
    return inspection

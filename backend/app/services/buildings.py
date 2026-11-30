"""Servicio: Edificaciones: búsqueda, registro, edición, consulta y PDF (MOD-02, MOD-04)."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.errors import ConflictError, NotFoundError
from app.models import Building, Inspection, Person
from app.schemas.buildings import (
    BuildingCreate,
    BuildingFilters,
    BuildingListItem,
    BuildingUpdate,
)
from app.schemas.common import Page
from app.services.ages import today_colombia
from app.services.filters import building_conditions

# Nombre que PostgreSQL da a UNIQUE (cadastral_code) en la migración 0001 (RN-01)
_DUPLICATE_MESSAGES = {
    "buildings_cadastral_code_key": "Ya existe una edificación con ese código catastral.",
}


def _get_building(db: Session, building_id: uuid.UUID) -> Building:
    building = db.get(Building, building_id)
    if building is None:
        raise NotFoundError("La edificación no existe.")
    return building


@contextmanager
def _unit_of_work(db: Session) -> Iterator[None]:
    """Unidad de trabajo (CODING-STANDARDS §1.2). Los cambios del bloque van en un *savepoint*:
    el índice único detecta el código catastral repetido en O(log n) y evita la carrera de dos
    inserciones simultáneas; su violación se traduce a `ConflictError`."""
    try:
        with db.begin_nested():
            yield
    except IntegrityError as exc:
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint in _DUPLICATE_MESSAGES:
            raise ConflictError(_DUPLICATE_MESSAGES[constraint]) from exc
        raise
    db.commit()


def create_building(db: Session, data: BuildingCreate) -> Building:
    """RF-02-02: crea la edificación sin repetir el código catastral (RN-01)."""
    building = Building(**data.model_dump())
    with _unit_of_work(db):
        db.add(building)
    db.refresh(building)
    return building


def get_building_by_cadastral_code(db: Session, cadastral_code: str) -> Building:
    """RF-02-01: coincidencia exacta del código catastral (sin espacios sobrantes)."""
    building = db.scalar(select(Building).where(Building.cadastral_code == cadastral_code.strip()))
    if building is None:
        raise NotFoundError("No existe una edificación con ese código catastral.")
    return building


def get_building_detail(db: Session, building_id: uuid.UUID) -> Building:
    """RF-04-03: ficha con el historial de inspecciones y su inspector, cargados en dos
    consultas adicionales en lugar de una por inspección."""
    building = db.scalar(
        select(Building)
        .where(Building.id == building_id)
        .options(
            selectinload(Building.inspections).selectinload(Inspection.inspector),
            selectinload(Building.people),
        )
        # Recarga el historial aunque la edificación ya esté en la sesión: así sale siempre en
        # el orden de la relación (inspected_at DESC)
        .execution_options(populate_existing=True)
    )
    if building is None:
        raise NotFoundError("La edificación no existe.")
    return building


def update_building(db: Session, building_id: uuid.UUID, data: BuildingUpdate) -> Building:
    """RF-02-03: edita los campos enviados. El código catastral y el sticker no llegan aquí:
    el schema los rechaza (CA-1, CA-2)."""
    building = _get_building(db, building_id)
    with _unit_of_work(db):
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(building, field, value)
    db.refresh(building)
    return building


_LIST_COLUMNS = [name for name in BuildingListItem.model_fields if name != "people_count"]


def search_buildings(db: Session, filters: BuildingFilters) -> Page[BuildingListItem]:
    """RF-04-01 y RF-04-02: edificaciones que cumplen todos los filtros, de 20 en 20 con el
    conteo total, la última inspección más reciente primero (CA-3)."""
    conditions = building_conditions(filters, today_colombia())
    total = db.scalar(select(func.count()).select_from(Building).where(*conditions))

    # DATA-MODEL §4.3: subconsulta COUNT agrupada por edificación, unida con LEFT JOIN para que
    # una edificación sin personas cuente 0
    people_counts = (
        select(Person.building_id, func.count().label("people_count"))
        .group_by(Person.building_id)
        .subquery()
    )
    # Solo las columnas de la tabla de resultados (RF-04-02 CA-1)
    columns = [getattr(Building, name) for name in _LIST_COLUMNS]
    rows = db.execute(
        select(*columns, func.coalesce(people_counts.c.people_count, 0).label("people_count"))
        .outerjoin(people_counts, people_counts.c.building_id == Building.id)
        .where(*conditions)
        # API §3.2; `cadastral_code` es único, así que el orden es estable entre páginas
        .order_by(Building.last_inspection_at.desc().nulls_last(), Building.cadastral_code)
        .offset((filters.page - 1) * filters.page_size)
        .limit(filters.page_size)
    ).all()

    items = [BuildingListItem.model_validate(row) for row in rows]
    return Page(items=items, total=total, page=filters.page, page_size=filters.page_size)

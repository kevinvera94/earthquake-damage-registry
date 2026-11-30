"""Traducción de los filtros de la consulta a condiciones SQL (RF-04-01, API §3.2).

Lógica pura: no consulta la BD y recibe `today` como parámetro para poder probarla
(CODING-STANDARDS §1.2, TESTING §2.1 `test_filters.py`). La consulta la arma
`services/buildings.py`.
"""

from datetime import date, datetime, time, timedelta

from sqlalchemy import ColumnElement, any_, exists, or_, select

from app.models import Building, Person
from app.schemas.buildings import NO_STICKER, BuildingFilters
from app.services.ages import COLOMBIA_TZ, birth_date_bounds


def _start_of_day(day: date) -> datetime:
    """Medianoche del día en Colombia: las fechas del filtro son días de calendario locales,
    mientras que `last_inspection_at` es un instante (`timestamptz`)."""
    return datetime.combine(day, time.min, tzinfo=COLOMBIA_TZ)


def _sticker_condition(stickers: list[str]) -> ColumnElement[bool]:
    """`current_sticker IN (...)`, y `IS NULL` si se pidió "Sin inspeccionar" (RF-02-05 CA-2)."""
    colors = [sticker for sticker in stickers if sticker != NO_STICKER]
    options = []
    if colors:
        options.append(Building.current_sticker.in_(colors))
    if NO_STICKER in stickers:
        options.append(Building.current_sticker.is_(None))
    return or_(*options)


def person_conditions(filters: BuildingFilters, today: date) -> list[ColumnElement[bool]]:
    """Condiciones sobre una persona. El rango etario se traduce a un intervalo de `birth_date`
    que usa el índice (DATA-MODEL §4.2); la edad no se guarda (RN-07)."""
    conditions: list[ColumnElement[bool]] = []
    if filters.tenure is not None:
        conditions.append(Person.tenure == filters.tenure)
    if filters.age_range is not None:
        after, on_or_before = birth_date_bounds(filters.age_range, today)
        if after is not None:
            conditions.append(Person.birth_date > after)
        if on_or_before is not None:
            conditions.append(Person.birth_date <= on_or_before)
    if filters.special_condition is not None:
        # `valor = ANY (special_conditions)`: la persona tiene esa condición entre las suyas
        conditions.append(filters.special_condition == any_(Person.special_conditions))
    if filters.population_type is not None:
        conditions.append(Person.population_type == filters.population_type)
    return conditions


def building_conditions(filters: BuildingFilters, today: date) -> list[ColumnElement[bool]]:
    """Condiciones del `WHERE` sobre `buildings`. Se combinan con Y (RF-04-01 CA-1); sin filtros
    la lista queda vacía y se listan todas (CA-3)."""
    conditions: list[ColumnElement[bool]] = []

    # Ubicación. "Contiene" sin distinguir mayúsculas; `autoescape` hace que un "%" o un "_"
    # escritos por el usuario se busquen tal cual y no como comodines
    if filters.comuna is not None:
        conditions.append(Building.comuna == filters.comuna)
    if filters.neighborhood is not None:
        conditions.append(Building.neighborhood.icontains(filters.neighborhood, autoescape=True))
    if filters.cadastral_code is not None:
        conditions.append(
            Building.cadastral_code.icontains(filters.cadastral_code, autoescape=True)
        )

    # Inspección. El rango de fechas incluye los dos extremos completos (hasta las 23:59:59
    # del día final); una edificación sin inspeccionar no cae en ningún rango
    if filters.sticker:
        conditions.append(_sticker_condition(filters.sticker))
    if filters.inspected_from is not None:
        conditions.append(Building.last_inspection_at >= _start_of_day(filters.inspected_from))
    # Con el último día representable no hay "día siguiente" que sumar: toda fecha ya cabe
    if filters.inspected_to is not None and filters.inspected_to < date.max:
        next_day = filters.inspected_to + timedelta(days=1)
        conditions.append(Building.last_inspection_at < _start_of_day(next_day))

    # Edificación y cobertura (RN-08); un booleano ausente es "Indiferente"
    if filters.sector is not None:
        conditions.append(Building.sector == filters.sector)
    for column, value in (
        (Building.is_insured, filters.is_insured),
        (Building.has_mortgage, filters.has_mortgage),
        (Building.has_leasing, filters.has_leasing),
    ):
        if value is not None:
            conditions.append(column == value)

    # Personas: un único EXISTS con todas las condiciones, para que las cumpla una misma persona
    # (RF-04-01 CA-2). Varios EXISTS separados dejarían que las cumplan personas distintas
    on_person = person_conditions(filters, today)
    if on_person:
        conditions.append(
            exists(select(Person.id).where(Person.building_id == Building.id, *on_person))
        )
    return conditions

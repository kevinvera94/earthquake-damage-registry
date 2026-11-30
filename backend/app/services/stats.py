"""Agregación de las cifras públicas (RF-05-01, RF-05-03).

Lógica pura: arma la respuesta a partir de conteos ya agrupados, sin consultar la BD
(CODING-STANDARDS §1.2, TESTING §2.1 `test_stats.py`). Las consultas viven en
`services/public.py`.
"""

from collections.abc import Iterable, Mapping
from datetime import date, datetime

from sqlalchemy import ColumnElement, and_

from app.enums import AgeRange, Sticker
from app.models import Person
from app.schemas.public import ComunaStats, PeopleByAgeRange, PublicStats, StickerCounts
from app.services.ages import birth_date_bounds

# Campo de `PeopleByAgeRange` que corresponde a cada rango etario
_AGE_RANGE_FIELDS = {
    AgeRange.CHILD: "child",
    AgeRange.ADOLESCENT: "adolescent",
    AgeRange.ADULT: "adult",
    AgeRange.SENIOR: "senior",
}


def age_range_condition(range_: AgeRange, today: date) -> ColumnElement[bool]:
    """La persona está en `range_` a `today`. Se expresa sobre `birth_date` porque la edad no se
    guarda (RN-07, DATA-MODEL §4.2): cada persona cae en exactamente un rango."""
    after, on_or_before = birth_date_bounds(range_, today)
    conditions: list[ColumnElement[bool]] = []
    if after is not None:
        conditions.append(Person.birth_date > after)
    if on_or_before is not None:
        conditions.append(Person.birth_date <= on_or_before)
    return and_(*conditions)


def build_stats(
    counts: Iterable[tuple[int, Sticker, int]],
    people_by_age: Mapping[AgeRange, int],
    last_updated_at: datetime | None,
) -> PublicStats:
    """Arma las cifras desde las filas `(comuna, sticker, edificaciones)`.

    Los totales por color y el total general salen de las mismas filas que la tabla por comuna,
    así que la suma por color es siempre igual al total (RF-05-03 CA-1). Las comunas sin
    edificaciones inspeccionadas no aparecen; las filas salen ordenadas por comuna."""
    colors = [sticker.value for sticker in Sticker]
    by_sticker = dict.fromkeys(colors, 0)
    by_comuna: dict[int, dict[str, int]] = {}
    for comuna, sticker, count in counts:
        by_comuna.setdefault(comuna, dict.fromkeys(colors, 0))[sticker.value] += count
        by_sticker[sticker.value] += count

    return PublicStats(
        total_inspected=sum(by_sticker.values()),
        by_sticker=StickerCounts(**by_sticker),
        by_comuna=[
            ComunaStats(comuna=comuna, **row, total=sum(row.values()))
            for comuna, row in sorted(by_comuna.items())
        ],
        people_by_age_range=PeopleByAgeRange(
            **{field: people_by_age.get(range_, 0) for range_, field in _AGE_RANGE_FIELDS.items()}
        ),
        last_updated_at=last_updated_at,
    )

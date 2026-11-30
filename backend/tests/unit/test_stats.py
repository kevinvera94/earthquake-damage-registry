"""RF-05-01, RF-05-03 y RN-09: agregación de las cifras públicas sobre datos en memoria
(TESTING §2.1, §2.5)."""

from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.enums import AgeRange, Sticker
from app.schemas.public import PublicStats, StickerCounts
from app.services.stats import age_range_condition, build_stats

TODAY = date(2026, 11, 24)
UPDATED = datetime(2026, 11, 28, 15, 4, tzinfo=timezone.utc)

COUNTS = [
    (3, Sticker.RED, 2),
    (1, Sticker.GREEN, 5),
    (3, Sticker.GREEN, 1),
    (0, Sticker.YELLOW, 4),
    (1, Sticker.YELLOW, 3),
]


def test_build_stats_sum_by_color_equals_total() -> None:
    """RF-05-03 CA-1: la suma por color es igual al total de inspeccionadas."""
    stats = build_stats(COUNTS, {}, UPDATED)

    assert stats.by_sticker == StickerCounts(green=6, yellow=7, red=2)
    assert stats.total_inspected == 15
    assert sum(row.total for row in stats.by_comuna) == stats.total_inspected


def test_build_stats_table_by_comuna() -> None:
    """RF-05-01 CA-2: una fila por comuna con datos, con sus colores y total, ordenada; la
    rural (0) va primero."""
    stats = build_stats(COUNTS, {}, UPDATED)

    assert [row.model_dump() for row in stats.by_comuna] == [
        {"comuna": 0, "green": 0, "yellow": 4, "red": 0, "total": 4},
        {"comuna": 1, "green": 5, "yellow": 3, "red": 0, "total": 8},
        {"comuna": 3, "green": 1, "yellow": 0, "red": 2, "total": 3},
    ]


def test_build_stats_people_by_age_range_with_missing_ranges_as_zero() -> None:
    """RF-05-01 CA-3: los cuatro rangos siempre aparecen, con sus claves de RF-03-03."""
    stats = build_stats([], {AgeRange.CHILD: 3, AgeRange.SENIOR: 2}, None)

    assert stats.model_dump(mode="json")["people_by_age_range"] == {
        "0-9": 3,
        "10-17": 0,
        "18-59": 0,
        "60+": 2,
    }


def test_build_stats_without_data() -> None:
    """Sin inspecciones ni personas: todo en cero y sin fecha de actualización."""
    stats = build_stats([], {}, None)

    assert stats.model_dump(mode="json") == {
        "total_inspected": 0,
        "by_sticker": {"green": 0, "yellow": 0, "red": 0},
        "by_comuna": [],
        "people_by_age_range": {"0-9": 0, "10-17": 0, "18-59": 0, "60+": 0},
        "last_updated_at": None,
    }


def test_public_stats_schema_is_closed() -> None:
    """RF-05-02 / RN-09: el esquema no admite campos que no estén declarados, así que no puede
    llevar datos personales."""
    data = build_stats(COUNTS, {}, UPDATED).model_dump()

    with pytest.raises(ValidationError):
        PublicStats(**data, address="Calle 1 # 1-23")


@pytest.mark.parametrize(
    ("range_", "operators", "bounds"),
    [
        (AgeRange.CHILD, [">"], [date(2016, 11, 24)]),
        (AgeRange.ADULT, [">", "<="], [date(1966, 11, 24), date(2008, 11, 24)]),
        (AgeRange.SENIOR, ["<="], [date(1966, 11, 24)]),
    ],
)
def test_age_range_condition_uses_birth_date(
    range_: AgeRange, operators: list[str], bounds: list[date]
) -> None:
    """El rango etario se cuenta sobre `birth_date` (RN-07): la edad no se guarda."""
    compiled = age_range_condition(range_, TODAY).compile(dialect=postgresql.dialect())
    sql = str(compiled)

    assert sql.count("people.birth_date") == len(operators)
    assert all(f"people.birth_date {op} " in sql for op in operators)
    assert sorted(compiled.params.values()) == bounds

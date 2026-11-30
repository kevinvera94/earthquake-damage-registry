"""RF-04-01: traducción de los parámetros de la consulta a condiciones SQL (TESTING §2.1, §2.5)."""

from datetime import date, datetime
from typing import Any

import pytest
from sqlalchemy import ColumnElement
from sqlalchemy.dialects import postgresql

from app.enums import AgeRange, PopulationType, Sector, SpecialCondition, Sticker, Tenure
from app.schemas.buildings import BuildingFilters
from app.services.ages import COLOMBIA_TZ
from app.services.filters import building_conditions, person_conditions

TODAY = date(2026, 11, 24)


def compiled(condition: ColumnElement[bool]) -> tuple[str, dict[str, Any]]:
    """SQL de PostgreSQL de una condición y sus parámetros."""
    result = condition.compile(dialect=postgresql.dialect())
    return str(result), result.params


def conditions_for(**filters: Any) -> list[ColumnElement[bool]]:
    return building_conditions(BuildingFilters(**filters), TODAY)


# ---------------------------------------------------------------------------
# Sin filtros y combinación (CA-1, CA-3)
# ---------------------------------------------------------------------------


def test_building_conditions_without_filters_is_empty() -> None:
    """RF-04-01 CA-3: sin filtros no hay condiciones y se listan todas."""
    assert conditions_for() == []


def test_building_conditions_one_condition_per_group() -> None:
    """RF-04-01 CA-1: cada filtro aporta su condición y todas se combinan con Y."""
    conditions = conditions_for(
        comuna=3,
        sticker=["red"],
        sector=Sector.HEALTH,
        is_insured=True,
        tenure=Tenure.TENANT,
    )

    assert len(conditions) == 5


# ---------------------------------------------------------------------------
# Ubicación
# ---------------------------------------------------------------------------


def test_building_conditions_comuna_is_equality() -> None:
    sql, params = compiled(conditions_for(comuna=0)[0])

    assert "buildings.comuna = " in sql
    assert list(params.values()) == [0]


@pytest.mark.parametrize("field", ["neighborhood", "cadastral_code"])
def test_building_conditions_text_is_case_insensitive_contains(field: str) -> None:
    """API §3.2: `ILIKE %valor%`."""
    sql, params = compiled(conditions_for(**{field: "  San Anto "})[0])

    assert f"buildings.{field} ILIKE" in sql
    assert list(params.values()) == ["San Anto"]


def test_building_conditions_text_escapes_wildcards() -> None:
    """Un "%" o un "_" escritos por el usuario se buscan tal cual, no como comodines."""
    sql, params = compiled(conditions_for(cadastral_code="76_00%")[0])

    assert "ESCAPE" in sql
    assert list(params.values()) == ["76/_00/%"]


@pytest.mark.parametrize("value", ["", "   "])
def test_building_conditions_blank_text_is_ignored(value: str) -> None:
    """`?neighborhood=` vacío equivale a no filtrar."""
    assert conditions_for(neighborhood=value, cadastral_code=value) == []


# ---------------------------------------------------------------------------
# Inspección
# ---------------------------------------------------------------------------


def test_building_conditions_sticker_colors_use_in() -> None:
    sql, params = compiled(conditions_for(sticker=["red", "yellow"])[0])

    assert "buildings.current_sticker IN" in sql
    assert "IS NULL" not in sql
    assert list(params.values()) == [[Sticker.RED, Sticker.YELLOW]]


def test_building_conditions_sticker_none_is_null() -> None:
    """API §3.2: `none` = "Sin inspeccionar" = `current_sticker IS NULL`."""
    sql, _ = compiled(conditions_for(sticker=["none"])[0])

    assert sql == "buildings.current_sticker IS NULL"


def test_building_conditions_sticker_color_and_none_are_alternatives() -> None:
    """Selección múltiple: rojo **o** sin inspeccionar, en una sola condición."""
    conditions = conditions_for(sticker=["red", "none"])

    sql, _ = compiled(conditions[0])
    assert len(conditions) == 1
    assert "buildings.current_sticker IN" in sql
    assert " OR buildings.current_sticker IS NULL" in sql


def test_building_conditions_inspected_dates_are_whole_days_in_colombia() -> None:
    """Desde las 00:00 del día inicial hasta antes de las 00:00 del día siguiente al final, en
    hora de Colombia: el rango incluye los dos días completos."""
    start, end = conditions_for(inspected_from=date(2026, 9, 1), inspected_to=date(2026, 9, 30))

    start_sql, start_params = compiled(start)
    end_sql, end_params = compiled(end)
    assert "buildings.last_inspection_at >= " in start_sql
    assert list(start_params.values()) == [datetime(2026, 9, 1, tzinfo=COLOMBIA_TZ)]
    assert "buildings.last_inspection_at < " in end_sql
    assert list(end_params.values()) == [datetime(2026, 10, 1, tzinfo=COLOMBIA_TZ)]


def test_building_conditions_inspected_to_max_date_adds_no_upper_bound() -> None:
    """Sumar un día a `date.max` desbordaría: el último día representable no limita nada."""
    assert conditions_for(inspected_to=date.max) == []


def test_building_filters_from_after_to_is_rejected() -> None:
    with pytest.raises(ValueError, match="posterior"):
        BuildingFilters(inspected_from=date(2026, 10, 2), inspected_to=date(2026, 10, 1))


# ---------------------------------------------------------------------------
# Edificación y cobertura (RN-08)
# ---------------------------------------------------------------------------


def test_building_conditions_sector_is_equality() -> None:
    sql, params = compiled(conditions_for(sector=Sector.EDUCATION)[0])

    assert "buildings.sector = " in sql
    assert list(params.values()) == [Sector.EDUCATION]


@pytest.mark.parametrize("field", ["is_insured", "has_mortgage", "has_leasing"])
@pytest.mark.parametrize("value", [True, False])
def test_building_conditions_coverage_yes_and_no_filter(field: str, value: bool) -> None:
    """ "Sí" y "No" filtran; "No" también es un filtro, no la ausencia de uno."""
    conditions = conditions_for(**{field: value})

    sql, _ = compiled(conditions[0])
    assert len(conditions) == 1
    assert sql == f"buildings.{field} = {str(value).lower()}"


def test_building_conditions_coverage_absent_is_indifferent() -> None:
    """Ausente = "Indiferente": no agrega condición."""
    assert conditions_for(is_insured=None, has_mortgage=None, has_leasing=None) == []


# ---------------------------------------------------------------------------
# Personas (RF-04-01 CA-2, DATA-MODEL §4.2)
# ---------------------------------------------------------------------------


def test_building_conditions_person_filters_use_a_single_exists() -> None:
    """RF-04-01 CA-2: todos los filtros de personas van en **un** EXISTS, así una misma persona
    debe cumplirlos todos."""
    conditions = conditions_for(
        tenure=Tenure.TENANT,
        age_range=AgeRange.SENIOR,
        special_condition=SpecialCondition.DISABILITY,
        population_type=PopulationType.CIVILIAN,
    )

    sql, _ = compiled(conditions[0])
    assert len(conditions) == 1
    assert sql.count("EXISTS") == 1
    for column in ("tenure", "birth_date", "special_conditions", "population_type"):
        assert f"people.{column}" in sql
    assert "people.building_id = buildings.id" in sql


def test_building_conditions_without_person_filters_has_no_exists() -> None:
    sql, _ = compiled(conditions_for(comuna=3)[0])

    assert "EXISTS" not in sql


@pytest.mark.parametrize(
    ("age_range", "expected"),
    [
        (AgeRange.CHILD, [("people.birth_date > ", date(2016, 11, 24))]),
        (
            AgeRange.ADOLESCENT,
            [
                ("people.birth_date > ", date(2008, 11, 24)),
                ("people.birth_date <= ", date(2016, 11, 24)),
            ],
        ),
        (
            AgeRange.ADULT,
            [
                ("people.birth_date > ", date(1966, 11, 24)),
                ("people.birth_date <= ", date(2008, 11, 24)),
            ],
        ),
        (AgeRange.SENIOR, [("people.birth_date <= ", date(1966, 11, 24))]),
    ],
)
def test_person_conditions_age_range_is_birth_date_interval(
    age_range: AgeRange, expected: list[tuple[str, date]]
) -> None:
    """DATA-MODEL §4.2: el rango se traduce a un intervalo de `birth_date` (hoy = 24-nov-2026)."""
    conditions = person_conditions(BuildingFilters(age_range=age_range), TODAY)

    assert len(conditions) == len(expected)
    for condition, (operator, bound) in zip(conditions, expected, strict=True):
        sql, params = compiled(condition)
        assert operator in sql
        assert list(params.values()) == [bound]


def test_person_conditions_special_condition_searches_the_array() -> None:
    sql, params = compiled(
        person_conditions(BuildingFilters(special_condition=SpecialCondition.VULNERABLE), TODAY)[0]
    )

    assert "= ANY (people.special_conditions)" in sql
    assert list(params.values()) == [SpecialCondition.VULNERABLE]


def test_person_conditions_without_person_filters_is_empty() -> None:
    assert person_conditions(BuildingFilters(comuna=3, is_insured=True), TODAY) == []

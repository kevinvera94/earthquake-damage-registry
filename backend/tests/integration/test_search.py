"""RF-04-01 y RF-04-02: consulta de edificaciones con filtros combinables (API §3.2)."""

from collections.abc import Callable
from datetime import date, datetime, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user
from app.enums import PopulationType, Sector, SpecialCondition, Sticker, Tenure
from app.main import app
from app.models import Building, Inspection, Person, Profile
from app.services.ages import COLOMBIA_TZ, today_colombia

URL = "/api/buildings"


def search(client: TestClient, **params: Any) -> dict[str, Any]:
    response = client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def codes(body: dict[str, Any]) -> list[str]:
    return [item["cadastral_code"] for item in body["items"]]


def years_ago(years: int) -> date:
    """Fecha de nacimiento de alguien que cumple `years` años hoy (en Colombia)."""
    today = today_colombia()
    try:
        return today.replace(year=today.year - years)
    except ValueError:
        # Hoy es 29 de febrero y ese año no lo tiene: igual que `ages._years_before`
        return today.replace(year=today.year - years, day=28)


@pytest.fixture(autouse=True)
def _logged_in(as_user: Callable[..., Profile]) -> None:
    """La consulta es del área privada: cada prueba entra como inspector salvo que diga otra."""
    as_user()


# ---------------------------------------------------------------------------
# Resultados — RF-04-02
# ---------------------------------------------------------------------------


def test_search_without_filters_lists_all_buildings(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    """RF-04-01 CA-3."""
    make_building(cadastral_code="A")
    make_building(cadastral_code="B")

    body = search(client)

    assert body["total"] == 2
    assert sorted(codes(body)) == ["A", "B"]


def test_search_item_has_only_result_table_columns(
    client: TestClient,
    make_inspection: Callable[..., Inspection],
    make_person: Callable[..., Person],
) -> None:
    """RF-04-02 CA-1 / API §3.2: columnas de la tabla, con sticker vigente y número de personas."""
    inspected_at = datetime(2026, 9, 1, 15, 0, tzinfo=timezone.utc)
    building = make_inspection(inspected_at=inspected_at, sticker=Sticker.YELLOW).building
    make_person(building=building)
    make_person(building=building)

    item = search(client)["items"][0]

    assert set(item) == {
        "id",
        "cadastral_code",
        "address",
        "comuna",
        "neighborhood",
        "sector",
        "current_sticker",
        "last_inspection_at",
        "people_count",
    }
    assert item["id"] == str(building.id)
    assert item["current_sticker"] == "yellow"
    assert datetime.fromisoformat(item["last_inspection_at"]) == inspected_at
    assert item["people_count"] == 2


def test_search_building_without_people_has_count_zero(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    make_building()

    assert search(client)["items"][0]["people_count"] == 0


def test_search_orders_by_last_inspection_newest_first_then_uninspected(
    client: TestClient,
    make_building: Callable[..., Building],
    make_inspection: Callable[..., Inspection],
) -> None:
    """RF-04-02 CA-3 / API §3.2: `last_inspection_at DESC NULLS LAST, cadastral_code`."""
    make_building(cadastral_code="Z-SIN")
    make_building(cadastral_code="A-SIN")
    for code, day in (("OLD", 1), ("NEW", 20), ("MID", 10)):
        make_inspection(
            building=make_building(cadastral_code=code),
            inspected_at=datetime(2026, 9, day, tzinfo=timezone.utc),
        )

    assert codes(search(client)) == ["NEW", "MID", "OLD", "A-SIN", "Z-SIN"]


def test_search_paginates_with_correct_total(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    """RF-04-02 CA-2: el total cuenta todos los resultados, no solo los de la página."""
    for n in range(25):
        make_building(cadastral_code=f"C{n:02d}")

    first = search(client)
    second = search(client, page=2)

    assert (first["total"], first["page"], first["page_size"]) == (25, 1, 20)
    assert len(first["items"]) == 20
    assert (second["total"], second["page"]) == (25, 2)
    assert codes(second) == [f"C{n:02d}" for n in range(20, 25)]
    assert set(codes(first)).isdisjoint(codes(second))


def test_search_total_counts_filtered_results_across_pages(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    for n in range(7):
        make_building(cadastral_code=f"S{n}", sector=Sector.HEALTH)
    make_building(sector=Sector.EDUCATION)

    body = search(client, sector="health", page=2, page_size=5)

    assert body["total"] == 7
    assert codes(body) == ["S5", "S6"]


def test_search_page_past_the_end_is_empty_but_keeps_total(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    make_building()

    body = search(client, page=3)

    assert body["items"] == []
    assert body["total"] == 1


@pytest.mark.parametrize("params", [{"page": 0}, {"page_size": 0}, {"page_size": 101}])
def test_search_invalid_pagination_returns_422(client: TestClient, params: dict[str, int]) -> None:
    """API §1: `page_size` máximo 100."""
    assert client.get(URL, params=params).status_code == 422


# ---------------------------------------------------------------------------
# Ubicación
# ---------------------------------------------------------------------------


def test_search_by_comuna_including_rural(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    make_building(cadastral_code="RURAL", comuna=0)
    make_building(cadastral_code="C3", comuna=3)

    assert codes(search(client, comuna=0)) == ["RURAL"]


def test_search_by_neighborhood_contains_ignoring_case(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    """RF-04-01: barrio "contiene"."""
    make_building(cadastral_code="SA", neighborhood="San Antonio")
    make_building(cadastral_code="SF", neighborhood="San Fernando")
    make_building(cadastral_code="GR", neighborhood="Granada")

    assert sorted(codes(search(client, neighborhood="san"))) == ["SA", "SF"]
    assert codes(search(client, neighborhood="ANTON")) == ["SA"]


def test_search_by_cadastral_code_contains(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    make_building(cadastral_code="760010100123")
    make_building(cadastral_code="760010200999")

    assert codes(search(client, cadastral_code="0123")) == ["760010100123"]


def test_search_wildcards_are_literal(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    """Un "%" del usuario no es comodín: no devuelve todas las edificaciones."""
    make_building(neighborhood="Granada")

    assert search(client, neighborhood="%")["total"] == 0


def test_search_blank_text_filter_is_ignored(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    make_building()

    assert search(client, neighborhood="", cadastral_code="  ")["total"] == 1


# ---------------------------------------------------------------------------
# Inspección
# ---------------------------------------------------------------------------


@pytest.fixture
def one_of_each_sticker(
    make_building: Callable[..., Building], make_inspection: Callable[..., Inspection]
) -> None:
    make_building(cadastral_code="NONE")
    for sticker in Sticker:
        make_inspection(
            building=make_building(cadastral_code=sticker.value.upper()), sticker=sticker
        )


@pytest.mark.usefixtures("one_of_each_sticker")
def test_search_by_sticker(client: TestClient) -> None:
    assert codes(search(client, sticker="red")) == ["RED"]


@pytest.mark.usefixtures("one_of_each_sticker")
def test_search_sticker_none_lists_uninspected(client: TestClient) -> None:
    """API §3.2: `sticker=none` = "Sin inspeccionar" (RF-02-05 CA-2)."""
    assert codes(search(client, sticker="none")) == ["NONE"]


@pytest.mark.usefixtures("one_of_each_sticker")
def test_search_multiple_stickers_are_alternatives(client: TestClient) -> None:
    """Selección múltiple: `?sticker=red&sticker=none` trae las rojas **o** las sin inspeccionar."""
    assert sorted(codes(search(client, sticker=["red", "none"]))) == ["NONE", "RED"]


def test_search_sticker_uses_current_one_not_history(
    client: TestClient,
    make_building: Callable[..., Building],
    make_inspection: Callable[..., Inspection],
) -> None:
    """RN-02: filtra por el sticker vigente; una inspección roja ya superada no cuenta."""
    building = make_building()
    make_inspection(
        building=building,
        sticker=Sticker.RED,
        inspected_at=datetime(2026, 9, 1, tzinfo=timezone.utc),
    )
    make_inspection(
        building=building,
        sticker=Sticker.GREEN,
        inspected_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
    )

    assert search(client, sticker="red")["total"] == 0
    assert search(client, sticker="green")["total"] == 1


def test_search_by_inspection_dates_includes_whole_days_in_colombia(
    client: TestClient,
    make_building: Callable[..., Building],
    make_inspection: Callable[..., Inspection],
) -> None:
    """El rango incluye los dos extremos completos en hora de Colombia. 23:30 del 30-sep en
    Colombia ya es 1-oct en UTC, y debe entrar en "hasta 30-sep"."""
    for code, moment in (
        ("BEFORE", datetime(2026, 8, 31, 23, 59, tzinfo=COLOMBIA_TZ)),
        ("FIRST", datetime(2026, 9, 1, 0, 0, tzinfo=COLOMBIA_TZ)),
        ("LAST", datetime(2026, 9, 30, 23, 30, tzinfo=COLOMBIA_TZ)),
        ("AFTER", datetime(2026, 10, 1, 0, 0, tzinfo=COLOMBIA_TZ)),
    ):
        make_inspection(building=make_building(cadastral_code=code), inspected_at=moment)
    make_building(cadastral_code="NONE")

    body = search(client, inspected_from="2026-09-01", inspected_to="2026-09-30")

    assert sorted(codes(body)) == ["FIRST", "LAST"]


def test_search_inspected_from_after_to_returns_422(client: TestClient) -> None:
    response = client.get(
        URL, params={"inspected_from": "2026-10-02", "inspected_to": "2026-10-01"}
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Edificación y cobertura (RN-08)
# ---------------------------------------------------------------------------


def test_search_by_sector(client: TestClient, make_building: Callable[..., Building]) -> None:
    make_building(cadastral_code="EDU", sector=Sector.EDUCATION)
    make_building(cadastral_code="VIV", sector=Sector.HOUSING)

    assert codes(search(client, sector="education")) == ["EDU"]


@pytest.fixture
def insured_and_not(make_building: Callable[..., Building]) -> None:
    make_building(cadastral_code="INSURED", is_insured=True, has_mortgage=True)
    make_building(cadastral_code="PLAIN", is_insured=False, has_mortgage=False)


@pytest.mark.usefixtures("insured_and_not")
@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({}, ["INSURED", "PLAIN"]),
        ({"is_insured": "true"}, ["INSURED"]),
        ({"is_insured": "false"}, ["PLAIN"]),
        ({"has_mortgage": "true"}, ["INSURED"]),
        ({"has_mortgage": "false"}, ["PLAIN"]),
        ({"has_leasing": "true"}, []),
        ({"has_leasing": "false"}, ["INSURED", "PLAIN"]),
    ],
)
def test_search_coverage_indifferent_yes_no(
    client: TestClient, params: dict[str, str], expected: list[str]
) -> None:
    """RF-04-01: cada cobertura es Sí / No / Indiferente (parámetro ausente)."""
    assert sorted(codes(search(client, **params))) == expected


# ---------------------------------------------------------------------------
# Personas — RF-04-01 CA-2
# ---------------------------------------------------------------------------


def test_search_tenant_and_senior_met_by_different_people_is_excluded(
    client: TestClient,
    make_building: Callable[..., Building],
    make_person: Callable[..., Person],
) -> None:
    """RF-04-01 CA-2: un arrendatario adulto y un propietario adulto mayor no hacen que la
    edificación cumpla "arrendatario + adulto mayor"."""
    building = make_building()
    make_person(building=building, tenure=Tenure.TENANT, birth_date=years_ago(30))
    make_person(building=building, tenure=Tenure.OWNER, birth_date=years_ago(70))

    assert search(client, tenure="tenant", age_range="60+")["total"] == 0
    # Cada filtro por separado sí la encuentra
    assert search(client, tenure="tenant")["total"] == 1
    assert search(client, age_range="60+")["total"] == 1


def test_search_tenant_and_senior_met_by_the_same_person_is_included(
    client: TestClient,
    make_building: Callable[..., Building],
    make_person: Callable[..., Person],
) -> None:
    building = make_building(cadastral_code="MATCH")
    make_person(building=building, tenure=Tenure.TENANT, birth_date=years_ago(70))
    make_person(building=building, tenure=Tenure.OWNER, birth_date=years_ago(30))

    body = search(client, tenure="tenant", age_range="60+")

    assert codes(body) == ["MATCH"]
    # El número de personas es el de la edificación, no el de las que cumplen el filtro
    assert body["items"][0]["people_count"] == 2


def test_search_person_filter_excludes_buildings_without_people(
    client: TestClient, make_building: Callable[..., Building], make_person: Callable[..., Person]
) -> None:
    make_building(cadastral_code="EMPTY")
    make_person(building=make_building(cadastral_code="OWNER"), tenure=Tenure.OWNER)

    assert codes(search(client, tenure="owner")) == ["OWNER"]


def test_search_building_with_several_matching_people_appears_once(
    client: TestClient, make_building: Callable[..., Building], make_person: Callable[..., Person]
) -> None:
    """El EXISTS no duplica filas: la edificación aparece una vez y el total no se infla."""
    building = make_building()
    for _ in range(3):
        make_person(building=building, tenure=Tenure.TENANT)

    body = search(client, tenure="tenant")

    assert body["total"] == 1
    assert len(body["items"]) == 1


@pytest.mark.parametrize(
    ("age_range", "ages_in_range", "ages_out_of_range"),
    [
        ("0-9", [0, 9], [10]),
        ("10-17", [10, 17], [9, 18]),
        ("18-59", [18, 59], [17, 60]),
        ("60+", [60, 95], [59]),
    ],
)
def test_search_by_age_range_limits(
    client: TestClient,
    make_building: Callable[..., Building],
    make_person: Callable[..., Person],
    age_range: str,
    ages_in_range: list[int],
    ages_out_of_range: list[int],
) -> None:
    """RN-07 / DATA-MODEL §4.2: el rango sale de la fecha de nacimiento, con límites exactos (el
    día del cumpleaños ya cuenta la edad nueva)."""
    for age in ages_in_range + ages_out_of_range:
        make_person(
            building=make_building(cadastral_code=f"AGE{age:02d}"), birth_date=years_ago(age)
        )

    body = search(client, age_range=age_range)

    assert sorted(codes(body)) == sorted(f"AGE{age:02d}" for age in ages_in_range)


def test_search_by_special_condition(
    client: TestClient, make_building: Callable[..., Building], make_person: Callable[..., Person]
) -> None:
    make_person(
        building=make_building(cadastral_code="DIS"),
        special_conditions=[SpecialCondition.VULNERABLE, SpecialCondition.DISABILITY],
    )
    make_person(building=make_building(cadastral_code="NONE"), special_conditions=[])

    assert codes(search(client, special_condition="disability")) == ["DIS"]


def test_search_by_population_type(
    client: TestClient, make_building: Callable[..., Building], make_person: Callable[..., Person]
) -> None:
    make_person(
        building=make_building(cadastral_code="MIL"), population_type=PopulationType.MILITARY
    )
    make_person(building=make_building(cadastral_code="CIV"))

    assert codes(search(client, population_type="military")) == ["MIL"]


# ---------------------------------------------------------------------------
# Combinación Y entre grupos — RF-04-01 CA-1
# ---------------------------------------------------------------------------


def test_search_filters_of_different_groups_combine_with_and(
    client: TestClient,
    make_building: Callable[..., Building],
    make_inspection: Callable[..., Inspection],
    make_person: Callable[..., Person],
) -> None:
    """Ubicación + inspección + cobertura + personas: solo la que cumple todos."""
    full = make_building(cadastral_code="ALL", comuna=3, is_insured=True)
    make_inspection(building=full, sticker=Sticker.RED)
    make_person(building=full, tenure=Tenure.TENANT)
    # Cada una falla en un solo grupo
    other_comuna = make_building(cadastral_code="COMUNA", comuna=4, is_insured=True)
    make_inspection(building=other_comuna, sticker=Sticker.RED)
    make_person(building=other_comuna, tenure=Tenure.TENANT)
    green = make_building(cadastral_code="GREEN", comuna=3, is_insured=True)
    make_inspection(building=green, sticker=Sticker.GREEN)
    make_person(building=green, tenure=Tenure.TENANT)
    uninsured = make_building(cadastral_code="UNINSURED", comuna=3, is_insured=False)
    make_inspection(building=uninsured, sticker=Sticker.RED)
    make_person(building=uninsured, tenure=Tenure.TENANT)
    owner = make_building(cadastral_code="OWNER", comuna=3, is_insured=True)
    make_inspection(building=owner, sticker=Sticker.RED)
    make_person(building=owner, tenure=Tenure.OWNER)

    body = search(client, comuna=3, sticker="red", is_insured="true", tenure="tenant")

    assert codes(body) == ["ALL"]
    assert body["total"] == 1


# ---------------------------------------------------------------------------
# Validación y acceso
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "params",
    [
        {"sticker": "orange"},
        {"comuna": 23},
        {"sector": "industry"},
        {"age_range": "18-60"},
        {"tenure": "guest"},
        {"is_insured": "quizas"},
        {"inspected_from": "ayer"},
        # Un parámetro mal escrito no debe devolver resultados sin filtrar
        {"stiker": "red"},
    ],
)
def test_search_invalid_params_return_422(client: TestClient, params: dict[str, Any]) -> None:
    assert client.get(URL, params=params).status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"page": 100_001},
        {"page": 10**20},
        {"neighborhood": "a\x00b"},
        {"cadastral_code": "\x00"},
    ],
)
def test_search_extreme_params_return_422_not_500(
    client: TestClient, params: dict[str, Any]
) -> None:
    """Valores que la BD no admite (OFFSET fuera de `bigint`, texto con NUL) se rechazan antes."""
    assert client.get(URL, params=params).status_code == 422


def test_search_last_page_allowed_is_empty(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    make_building()

    body = search(client, page=100_000, page_size=100)

    assert (body["items"], body["total"]) == ([], 1)


def test_search_inspected_to_max_date_has_no_upper_bound(
    client: TestClient, make_inspection: Callable[..., Inspection]
) -> None:
    """`9999-12-31` es el último día representable: no hay día siguiente que sumar."""
    make_inspection()

    assert search(client, inspected_to="9999-12-31")["total"] == 1


def test_search_empty_params_are_ignored(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    """RF-04-01 CA-3: los controles sin seleccionar llegan vacíos (`?comuna=`) y no filtran."""
    make_building(cadastral_code="A")
    make_building(cadastral_code="B")
    params = {
        name: ""
        for name in (
            "comuna",
            "neighborhood",
            "sticker",
            "inspected_from",
            "inspected_to",
            "sector",
            "is_insured",
            "has_mortgage",
            "has_leasing",
            "tenure",
            "age_range",
            "special_condition",
            "population_type",
        )
    }

    assert search(client, **params)["total"] == 2


@pytest.mark.usefixtures("one_of_each_sticker")
def test_search_blank_sticker_among_others_is_ignored(client: TestClient) -> None:
    assert codes(search(client, sticker=["", "red"])) == ["RED"]


def test_search_without_user_is_rejected(
    client: TestClient, make_building: Callable[..., Building]
) -> None:
    """RN-10: la consulta es del área privada (el código exacto lo fija T-05)."""
    app.dependency_overrides.pop(get_current_user, None)
    make_building()

    assert client.get(URL).status_code in (401, 403)

"""RF-06-01: generador de datos ficticios (`scripts/seed.py`, T-19)."""

import uuid
from collections import Counter
from collections.abc import Callable

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.enums import AgeRange, DocumentType, PopulationType, SpecialCondition, Sticker, Tenure
from app.models import Building, Inspection, Person, Profile
from app.services.ages import age, age_range
from scripts import seed

INSPECTORS = [uuid.UUID(int=1), uuid.UUID(int=2)]


@pytest.fixture(scope="module")
def rows() -> dict[str, list[dict]]:
    """Una muestra grande para que las proporciones sean estables."""
    return seed.generate(2000, seed=42, inspector_ids=INSPECTORS)


def count(db_session: Session, model: type) -> int:
    return db_session.scalar(select(func.count()).select_from(model))


# ---------------------------------------------------------------------------
# Generación (sin BD)
# ---------------------------------------------------------------------------


def test_generate_same_data_whatever_the_number_of_users() -> None:
    """CA-1: local (un usuario) y producción (varios) dan las mismas edificaciones y personas;
    solo cambia quién firma cada inspección."""
    one = seed.generate(50, seed=7, inspector_ids=[uuid.UUID(int=1)])
    three = seed.generate(50, seed=7, inspector_ids=[uuid.UUID(int=n) for n in (1, 2, 3)])

    assert one["buildings"] == three["buildings"]
    assert one["people"] == three["people"]
    without_inspector = [
        [{k: v for k, v in i.items() if k != "inspector_id"} for i in run["inspections"]]
        for run in (one, three)
    ]
    assert without_inspector[0] == without_inspector[1]


def test_generate_same_seed_same_data() -> None:
    """CA-1: resultado reproducible."""
    first = seed.generate(50, seed=7, inspector_ids=INSPECTORS)
    second = seed.generate(50, seed=7, inspector_ids=list(reversed(INSPECTORS)))

    assert first == second
    assert first != seed.generate(50, seed=8, inspector_ids=INSPECTORS)


def test_generate_sticker_distribution_close_to_report_050(rows: dict[str, list[dict]]) -> None:
    """CA-2: ≈ 27 % rojo, 38 % amarillo, 35 % verde."""
    stickers = Counter(b["current_sticker"] for b in rows["buildings"])
    total = len(rows["buildings"])

    assert stickers[Sticker.RED] / total == pytest.approx(0.27, abs=0.03)
    assert stickers[Sticker.YELLOW] / total == pytest.approx(0.38, abs=0.03)
    assert stickers[Sticker.GREEN] / total == pytest.approx(0.35, abs=0.03)


def test_generate_current_sticker_is_the_latest_inspection(rows: dict[str, list[dict]]) -> None:
    """RN-02: el vigente y su fecha son los de la inspección más reciente."""
    latest: dict[uuid.UUID, dict] = {}
    for inspection in rows["inspections"]:
        current = latest.get(inspection["building_id"])
        if current is None or inspection["inspected_at"] > current["inspected_at"]:
            latest[inspection["building_id"]] = inspection

    for building in rows["buildings"]:
        inspection = latest[building["id"]]
        assert building["current_sticker"] == inspection["sticker"]
        assert building["last_inspection_at"] == inspection["inspected_at"]


def test_generate_inspections_between_earthquake_and_cutoff(rows: dict[str, list[dict]]) -> None:
    """RF-02-04 CA-2: ni antes del sismo ni después del corte; al minuto y sin dos visitas a la
    misma hora en una edificación (la última es una sola, RN-02)."""
    moments = [(i["building_id"], i["inspected_at"]) for i in rows["inspections"]]
    assert len(set(moments)) == len(moments)
    for inspection in rows["inspections"]:
        assert inspection["inspected_at"].second == 0
        assert seed.EARTHQUAKE_AT <= inspection["inspected_at"] <= seed.LAST_INSPECTION_AT
        assert inspection["inspector_id"] in INSPECTORS


def test_generate_about_20_percent_reinspected(rows: dict[str, list[dict]]) -> None:
    """CA-4 / FASE-05: ≈ 20 % con más de una inspección."""
    visits = Counter(i["building_id"] for i in rows["inspections"])
    reinspected = sum(1 for n in visits.values() if n > 1)

    assert reinspected / len(rows["buildings"]) == pytest.approx(0.20, abs=0.03)


def test_generate_unique_cadastral_codes(rows: dict[str, list[dict]]) -> None:
    """RN-01."""
    codes = [b["cadastral_code"] for b in rows["buildings"]]

    assert len(set(codes)) == len(codes)
    assert all(len(code) == 30 and code.isdigit() for code in codes)


def test_generate_zero_to_six_people_per_building(rows: dict[str, list[dict]]) -> None:
    """CA-3."""
    per_building = Counter(p["building_id"] for p in rows["people"])
    counts = [per_building.get(b["id"], 0) for b in rows["buildings"]]

    assert min(counts) == 0
    assert max(counts) == 6


def test_generate_every_category_is_represented(rows: dict[str, list[dict]]) -> None:
    """CA-3: todos los rangos etarios, vínculos, condiciones y tipos de población."""
    people = rows["people"]

    assert {age_range(p["birth_date"], seed.REFERENCE_DATE) for p in people} == set(AgeRange)
    assert {p["tenure"] for p in people} == set(Tenure)
    assert {c for p in people for c in p["special_conditions"]} == set(SpecialCondition)
    assert {p["population_type"] for p in people} == set(PopulationType)
    assert {p["document_type"] for p in people} == set(DocumentType)


def test_generate_people_respect_duplicate_rules(rows: dict[str, list[dict]]) -> None:
    """RN-06: en una edificación no se repite el documento ni, sin documento, el nombre y la
    fecha de nacimiento."""
    documented = [
        (p["building_id"], p["document_type"], p["document_number"])
        for p in rows["people"]
        if p["document_type"] != DocumentType.NONE
    ]
    undocumented = [
        (p["building_id"], p["normalized_name"], p["birth_date"])
        for p in rows["people"]
        if p["document_type"] == DocumentType.NONE
    ]

    assert len(set(documented)) == len(documented)
    assert len(set(undocumented)) == len(undocumented)


def test_generate_documents_are_not_real(rows: dict[str, list[dict]]) -> None:
    """CA-5: 10 dígitos empezando por 9, una forma que no tiene ningún documento emitido; y el
    tipo coincide con la edad (RC < 7, TI < 18)."""
    for person in rows["people"]:
        number = person["document_number"]
        if person["document_type"] == DocumentType.NONE:
            assert number is None
            continue
        assert len(number) == 10 and number.startswith("9")
        years = age(person["birth_date"], seed.REFERENCE_DATE)
        if person["document_type"] == DocumentType.RC:
            assert years < 7
        if person["document_type"] == DocumentType.TI:
            assert 7 <= years < 18


# ---------------------------------------------------------------------------
# Carga en la BD
# ---------------------------------------------------------------------------


def test_seed_database_loads_everything(
    db_session: Session, make_profile: Callable[..., Profile]
) -> None:
    make_profile()

    rows = seed.seed_database(db_session, buildings=40, seed=3, reset_first=False)

    assert count(db_session, Building) == 40
    assert count(db_session, Inspection) == len(rows["inspections"])
    assert count(db_session, Person) == len(rows["people"])


def test_seed_database_reset_keeps_users(
    db_session: Session,
    make_profile: Callable[..., Profile],
    make_building: Callable[..., Building],
) -> None:
    """CA-7: `--reset` reemplaza los datos y no borra usuarios."""
    make_profile()
    make_profile()
    make_building()

    seed.seed_database(db_session, buildings=5, seed=3, reset_first=True)

    assert count(db_session, Profile) == 2
    assert count(db_session, Building) == 5


def test_seed_database_without_reset_refuses_existing_data(
    db_session: Session,
    make_profile: Callable[..., Profile],
    make_building: Callable[..., Building],
) -> None:
    """Sin `--reset` no mezcla datos: los códigos catastrales podrían repetirse."""
    make_profile()
    make_building()

    with pytest.raises(RuntimeError, match="--reset"):
        seed.seed_database(db_session, buildings=5, seed=3, reset_first=False)

    assert count(db_session, Building) == 1


def test_seed_database_without_active_users_fails(
    db_session: Session, make_profile: Callable[..., Profile]
) -> None:
    """Las inspecciones necesitan un inspector (RN-04)."""
    make_profile(is_active=False)

    with pytest.raises(RuntimeError, match="create_admin"):
        seed.seed_database(db_session, buildings=5, seed=3, reset_first=False)


# ---------------------------------------------------------------------------
# Línea de comandos (sin tocar la BD)
# ---------------------------------------------------------------------------


def test_main_reset_without_confirmation_changes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda prompt: "no")

    def must_not_run(*args: object, **kwargs: object) -> None:
        raise AssertionError("no debe cargar sin confirmación")

    monkeypatch.setattr(seed, "seed_database", must_not_run)

    assert seed.main(["--reset"]) == 1


def test_main_rejects_zero_buildings() -> None:
    with pytest.raises(SystemExit):
        seed.main(["--buildings", "0"])

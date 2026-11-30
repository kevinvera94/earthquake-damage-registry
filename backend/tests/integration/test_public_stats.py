"""RF-05-01 a RF-05-03 y RN-09: cifras del área pública (API §3.1, TESTING §2.1)."""

import json
from collections.abc import Callable
from datetime import date, datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.enums import Sticker
from app.models import Building, Inspection, Person
from app.services.ages import today_colombia

URL = "/api/public/stats"


def get_stats(client: TestClient) -> dict[str, Any]:
    response = client.get(URL)
    assert response.status_code == 200, response.text
    return response.json()


def years_ago(years: int) -> date:
    """Fecha de nacimiento de alguien que cumple `years` años hoy (en Colombia)."""
    today = today_colombia()
    return today.replace(year=today.year - years)


def test_stats_without_token_and_without_data(client: TestClient) -> None:
    """RF-05-02 CA-1 y AUTH §4: responde sin token; sin datos, todo en cero."""
    assert get_stats(client) == {
        "total_inspected": 0,
        "by_sticker": {"green": 0, "yellow": 0, "red": 0},
        "by_comuna": [],
        "people_by_age_range": {"0-9": 0, "10-17": 0, "18-59": 0, "60+": 0},
        "last_updated_at": None,
    }


def test_stats_counts_only_current_sticker(
    client: TestClient,
    make_building: Callable[..., Building],
    make_inspection: Callable[..., Inspection],
) -> None:
    """RF-05-01 CA-1 y CA-2: cuenta el sticker vigente (no el historial) y solo las
    edificaciones inspeccionadas; RF-05-03 CA-1: la suma por color es el total."""
    reinspected = make_building(comuna=3)
    make_inspection(building=reinspected, sticker=Sticker.RED)
    make_inspection(
        building=reinspected,
        sticker=Sticker.GREEN,
        inspected_at=datetime(2026, 10, 1, 15, 0, tzinfo=timezone.utc),
    )
    make_inspection(building=make_building(comuna=3), sticker=Sticker.YELLOW)
    make_inspection(building=make_building(comuna=0), sticker=Sticker.RED)
    make_building(comuna=5)  # sin inspeccionar: no cuenta

    body = get_stats(client)

    assert body["total_inspected"] == 3
    assert body["by_sticker"] == {"green": 1, "yellow": 1, "red": 1}
    assert sum(body["by_sticker"].values()) == body["total_inspected"]
    assert body["by_comuna"] == [
        {"comuna": 0, "green": 0, "yellow": 0, "red": 1, "total": 1},
        {"comuna": 3, "green": 1, "yellow": 1, "red": 0, "total": 2},
    ]


def test_stats_people_by_age_range(
    client: TestClient, make_person: Callable[..., Person]
) -> None:
    """RF-05-01 CA-3: personas por rango etario, con los límites de cada rango."""
    for years in (0, 9, 10, 17, 18, 59, 60, 95):
        make_person(birth_date=years_ago(years))

    assert get_stats(client)["people_by_age_range"] == {
        "0-9": 2,
        "10-17": 2,
        "18-59": 2,
        "60+": 2,
    }


def test_stats_last_updated_at_is_latest_inspection_or_person_change(
    client: TestClient,
    make_inspection: Callable[..., Inspection],
    make_person: Callable[..., Person],
) -> None:
    """RF-05-01 CA-4: la inspección registrada o el cambio de persona más reciente."""
    inspection = make_inspection()
    person = make_person()

    inspection.created_at = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)
    person.updated_at = datetime(2026, 11, 25, 10, 0, tzinfo=timezone.utc)
    assert get_stats(client)["last_updated_at"] == "2026-11-25T10:00:00Z"

    inspection.created_at = datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc)
    assert get_stats(client)["last_updated_at"] == "2026-11-27T18:30:00Z"


def test_stats_never_contains_personal_data(
    client: TestClient,
    make_building: Callable[..., Building],
    make_inspection: Callable[..., Inspection],
    make_person: Callable[..., Person],
) -> None:
    """RF-05-02 CA-2 y RN-09: ni las claves ni los valores de la respuesta contienen nombres,
    documentos, direcciones ni códigos catastrales sembrados en la prueba."""
    building = make_building(
        cadastral_code="76001SECRETO0000001", address="Carrera Secreta # 99-99"
    )
    make_inspection(building=building, notes="Observación privada")
    make_person(
        building=building,
        first_names="Nombreprivado",
        last_names="Apellidoprivado",
        document_number="9876543210",
    )

    response = client.get(URL)
    assert response.status_code == 200
    text = response.text

    for seeded in (
        "76001SECRETO0000001",
        "Carrera Secreta",
        "Observación privada",
        "Nombreprivado",
        "Apellidoprivado",
        "9876543210",
        str(building.id),
    ):
        assert seeded not in text

    keys: set[str] = set()

    def collect(value: Any) -> None:
        if isinstance(value, dict):
            keys.update(value)
            for item in value.values():
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)

    collect(json.loads(text))
    personal = {"name", "first_names", "last_names", "document", "address", "cadastral", "id"}
    assert not {k for k in keys if any(word in k for word in personal)}

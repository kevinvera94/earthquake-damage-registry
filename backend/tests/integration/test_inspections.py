"""RF-02-04 y RF-02-05: registrar inspecciones y sticker vigente (RN-02 a RN-04)."""

import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.enums import Sticker, UserRole
from app.main import app
from app.models import Building, Inspection, Profile

SEPT_1 = datetime(2026, 9, 1, 15, 0, tzinfo=timezone.utc)


def inspection_payload(**overrides: Any) -> dict[str, Any]:
    """Cuerpo válido de `POST /api/buildings/{id}/inspections` (API §3.3)."""
    payload: dict[str, Any] = {
        "inspected_at": "2026-11-24T14:30:00Z",
        "sticker": "yellow",
        "notes": "Grietas en fachada",
    }
    payload.update(overrides)
    return payload


def inspections_url(building_id: uuid.UUID) -> str:
    return f"/api/buildings/{building_id}/inspections"


def count_inspections(db_session: Session) -> int:
    return db_session.scalar(select(func.count()).select_from(Inspection))


# ---------------------------------------------------------------------------
# POST /api/buildings/{id}/inspections — RF-02-04
# ---------------------------------------------------------------------------


def test_create_inspection_valid_data_returns_201(
    client: TestClient, as_user: Callable[..., Profile], make_building: Callable[..., Building]
) -> None:
    as_user()
    building = make_building()

    response = client.post(inspections_url(building.id), json=inspection_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["building_id"] == str(building.id)
    assert body["sticker"] == "yellow"
    assert body["notes"] == "Grietas en fachada"
    assert datetime.fromisoformat(body["inspected_at"]) == datetime(
        2026, 11, 24, 14, 30, tzinfo=timezone.utc
    )
    uuid.UUID(body["id"])


def test_create_inspection_inspector_is_token_user(
    client: TestClient, as_user: Callable[..., Profile], make_building: Callable[..., Building]
) -> None:
    """RF-02-04 CA-1 / RN-04: el inspector es el usuario autenticado."""
    user = as_user()
    building = make_building()

    response = client.post(inspections_url(building.id), json=inspection_payload())

    assert response.json()["inspector"] == {"id": str(user.id), "full_name": user.full_name}


def test_create_inspection_choosing_inspector_returns_422(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_building: Callable[..., Building],
    make_profile: Callable[..., Profile],
    db_session: Session,
) -> None:
    """RF-02-04 CA-1: no se puede elegir otro inspector."""
    as_user()
    building = make_building()
    other = make_profile()

    response = client.post(
        inspections_url(building.id), json=inspection_payload(inspector_id=str(other.id))
    )

    assert response.status_code == 422
    assert count_inspections(db_session) == 0


def test_create_inspection_as_admin_returns_201(
    client: TestClient, as_user: Callable[..., Profile], make_building: Callable[..., Building]
) -> None:
    as_user(UserRole.ADMIN)

    response = client.post(inspections_url(make_building().id), json=inspection_payload())

    assert response.status_code == 201


def test_create_inspection_first_one_sets_current_sticker(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_building: Callable[..., Building],
    db_session: Session,
) -> None:
    """RF-02-04 CA-3 / DATA-MODEL §4.1: la edificación sin inspeccionar toma el sticker."""
    as_user()
    building = make_building()

    client.post(inspections_url(building.id), json=inspection_payload(sticker="red"))

    db_session.refresh(building)
    assert building.current_sticker is Sticker.RED
    assert building.last_inspection_at == datetime(2026, 11, 24, 14, 30, tzinfo=timezone.utc)


def test_create_inspection_newer_one_replaces_current_sticker(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_inspection: Callable[..., Inspection],
    db_session: Session,
) -> None:
    """F-2 reinspección: la más reciente pasa a ser la vigente (RN-02, RN-03)."""
    as_user()
    building = make_inspection(inspected_at=SEPT_1, sticker=Sticker.RED).building

    client.post(inspections_url(building.id), json=inspection_payload(sticker="green"))

    db_session.refresh(building)
    assert building.current_sticker is Sticker.GREEN
    assert building.last_inspection_at == datetime(2026, 11, 24, 14, 30, tzinfo=timezone.utc)


def test_create_inspection_older_than_last_keeps_current_sticker(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_inspection: Callable[..., Inspection],
    db_session: Session,
) -> None:
    """RN-02: una inspección con fecha anterior a la última no cambia el sticker vigente, pero
    sí queda en el historial."""
    as_user()
    building = make_inspection(inspected_at=SEPT_1, sticker=Sticker.YELLOW).building

    response = client.post(
        inspections_url(building.id),
        json=inspection_payload(inspected_at="2026-08-20T10:00:00-05:00", sticker="red"),
    )

    assert response.status_code == 201
    db_session.refresh(building)
    assert building.current_sticker is Sticker.YELLOW
    assert building.last_inspection_at == SEPT_1
    assert count_inspections(db_session) == 2


def test_create_inspection_same_date_as_last_replaces_current_sticker(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_inspection: Callable[..., Inspection],
    db_session: Session,
) -> None:
    """DATA-MODEL §4.1: `inspected_at >= last_inspection_at`; el empate lo gana la nueva."""
    as_user()
    building = make_inspection(inspected_at=SEPT_1, sticker=Sticker.YELLOW).building

    client.post(
        inspections_url(building.id),
        json=inspection_payload(inspected_at=SEPT_1.isoformat(), sticker="green"),
    )

    db_session.refresh(building)
    assert building.current_sticker is Sticker.GREEN


@pytest.mark.parametrize(
    "inspected_at",
    [
        "2026-08-09T23:59:59-05:00",
        # 04:59 UTC del 10-ago es todavía 9-ago en Colombia
        "2026-08-10T04:59:59Z",
        "2026-01-01T12:00:00Z",
    ],
)
def test_create_inspection_before_earthquake_returns_422(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_building: Callable[..., Building],
    db_session: Session,
    inspected_at: str,
) -> None:
    """RF-02-04 CA-2: la fecha no puede ser anterior al 10-ago-2026."""
    as_user()

    response = client.post(
        inspections_url(make_building().id), json=inspection_payload(inspected_at=inspected_at)
    )

    assert response.status_code == 422
    assert count_inspections(db_session) == 0


def test_create_inspection_at_earthquake_start_returns_201(
    client: TestClient, as_user: Callable[..., Profile], make_building: Callable[..., Building]
) -> None:
    """RF-02-04 CA-2: el límite es la medianoche del 10-ago-2026 en Colombia, inclusive."""
    as_user()

    response = client.post(
        inspections_url(make_building().id),
        json=inspection_payload(inspected_at="2026-08-10T00:00:00-05:00"),
    )

    assert response.status_code == 201


def test_create_inspection_future_date_returns_422(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_building: Callable[..., Building],
    db_session: Session,
) -> None:
    """RF-02-04 CA-2: la fecha no puede ser futura."""
    as_user()
    tomorrow = datetime.now(timezone.utc) + timedelta(days=1)

    response = client.post(
        inspections_url(make_building().id),
        json=inspection_payload(inspected_at=tomorrow.isoformat()),
    )

    assert response.status_code == 422
    assert count_inspections(db_session) == 0


def test_create_inspection_without_timezone_returns_422(
    client: TestClient, as_user: Callable[..., Profile], make_building: Callable[..., Building]
) -> None:
    """CODING-STANDARDS §1.1: nunca fechas sin zona horaria."""
    as_user()

    response = client.post(
        inspections_url(make_building().id),
        json=inspection_payload(inspected_at="2026-11-24T14:30:00"),
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "overrides",
    [
        {"sticker": "orange"},
        {"sticker": None},
        {"inspected_at": None},
        {"inspected_at": "ayer"},
    ],
)
def test_create_inspection_invalid_fields_returns_422(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_building: Callable[..., Building],
    overrides: dict[str, Any],
) -> None:
    as_user()

    response = client.post(
        inspections_url(make_building().id), json=inspection_payload(**overrides)
    )

    assert response.status_code == 422


@pytest.mark.parametrize("field", ["inspected_at", "sticker"])
def test_create_inspection_missing_required_field_returns_422(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_building: Callable[..., Building],
    field: str,
) -> None:
    as_user()
    payload = inspection_payload()
    del payload[field]

    response = client.post(inspections_url(make_building().id), json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize("notes", [None, "", "   "])
def test_create_inspection_without_notes_stores_null(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_building: Callable[..., Building],
    notes: str | None,
) -> None:
    """Las observaciones son opcionales; en blanco equivalen a no enviarlas."""
    as_user()

    response = client.post(
        inspections_url(make_building().id), json=inspection_payload(notes=notes)
    )

    assert response.status_code == 201
    assert response.json()["notes"] is None


def test_create_inspection_notes_are_trimmed(
    client: TestClient, as_user: Callable[..., Profile], make_building: Callable[..., Building]
) -> None:
    as_user()

    response = client.post(
        inspections_url(make_building().id), json=inspection_payload(notes="  Grietas  ")
    )

    assert response.json()["notes"] == "Grietas"


def test_create_inspection_unknown_building_returns_404(
    client: TestClient, as_user: Callable[..., Profile], db_session: Session
) -> None:
    as_user()

    response = client.post(inspections_url(uuid.uuid4()), json=inspection_payload())

    assert response.status_code == 404
    assert response.json() == {"detail": "La edificación no existe."}
    assert count_inspections(db_session) == 0


def test_create_inspection_user_without_profile_returns_404_and_saves_nothing(
    client: TestClient, make_building: Callable[..., Building], db_session: Session
) -> None:
    """La FK del inspector falla → error de dominio, no 500. La inspección y el sticker vigente
    van en la misma transacción: no queda ninguno de los dos (DATA-MODEL §4.1)."""
    ghost = Profile(id=uuid.uuid4(), full_name="Sin Perfil", email="x@example.com")
    app.dependency_overrides[get_current_user] = lambda: ghost
    building = make_building()

    response = client.post(inspections_url(building.id), json=inspection_payload())

    assert response.status_code == 404
    assert response.json() == {"detail": "El usuario de la sesión no tiene un perfil registrado."}
    assert count_inspections(db_session) == 0
    db_session.refresh(building)
    assert building.current_sticker is None


def test_create_inspection_without_user_is_rejected(
    client: TestClient, make_building: Callable[..., Building], db_session: Session
) -> None:
    """RN-10: sin usuario autenticado no se registra nada (el código exacto lo fija T-05)."""
    response = client.post(inspections_url(make_building().id), json=inspection_payload())

    assert response.status_code in (401, 403)
    assert count_inspections(db_session) == 0


# ---------------------------------------------------------------------------
# Historial — RF-02-05
# ---------------------------------------------------------------------------


def test_building_detail_lists_inspections_newest_first(
    client: TestClient, as_user: Callable[..., Profile], make_building: Callable[..., Building]
) -> None:
    """RF-02-05 CA-3: el historial va de la más reciente a la más antigua, sin importar el orden
    en que se registraron. La anterior se conserva (RN-02)."""
    as_user()
    building = make_building()
    for inspected_at in (
        "2026-09-15T10:00:00Z",
        "2026-11-01T10:00:00Z",
        "2026-08-20T10:00:00Z",
    ):
        client.post(
            inspections_url(building.id), json=inspection_payload(inspected_at=inspected_at)
        )

    response = client.get(f"/api/buildings/{building.id}")

    dates = [datetime.fromisoformat(i["inspected_at"]) for i in response.json()["inspections"]]
    assert dates == [
        datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
        datetime(2026, 9, 15, 10, tzinfo=timezone.utc),
        datetime(2026, 8, 20, 10, tzinfo=timezone.utc),
    ]


def test_building_detail_after_reinspection_shows_new_sticker_and_keeps_history(
    client: TestClient, as_user: Callable[..., Profile], make_building: Callable[..., Building]
) -> None:
    """RF-02-04 CA-3 y F-2: tras guardar, la ficha muestra el nuevo sticker vigente y la
    inspección anterior sigue en el historial con su inspector."""
    first_user = as_user(full_name="Inspector Uno")
    building = make_building()
    client.post(
        inspections_url(building.id),
        json=inspection_payload(inspected_at="2026-09-01T10:00:00Z", sticker="red"),
    )
    as_user(full_name="Inspector Dos")
    client.post(
        inspections_url(building.id),
        json=inspection_payload(inspected_at="2026-11-01T10:00:00Z", sticker="green"),
    )

    body = client.get(f"/api/buildings/{building.id}").json()

    assert body["current_sticker"] == "green"
    assert [i["sticker"] for i in body["inspections"]] == ["green", "red"]
    assert body["inspections"][1]["inspector"]["id"] == str(first_user.id)
    assert [i["inspector"]["full_name"] for i in body["inspections"]] == [
        "Inspector Dos",
        "Inspector Uno",
    ]

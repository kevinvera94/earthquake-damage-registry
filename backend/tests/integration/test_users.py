"""RF-01-04 y RF-01-05: API de usuarios, solo Administrador (AUTH §3, RN-10)."""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.enums import UserRole
from app.errors import ConflictError
from app.main import app
from app.models import Profile
from app.schemas.users import UserCreate
from app.services import users as users_service
from app.supabase_admin import get_supabase_admin
from tests.conftest import FakeSupabaseAdmin


@pytest.fixture(autouse=True)
def _fake_admin_api(fake_supabase_admin: FakeSupabaseAdmin) -> None:
    """La API usa el doble en memoria en lugar de Supabase (TESTING §2.2)."""
    app.dependency_overrides[get_supabase_admin] = lambda: fake_supabase_admin


def user_payload(**overrides: Any) -> dict[str, Any]:
    """Cuerpo válido de `POST /api/users` (API §3.3); cada prueba cambia lo que le importa."""
    payload: dict[str, Any] = {
        "full_name": "Juan Inspector",
        "email": "juan@example.com",
        "role": "inspector",
        "password": "temporal-123",
    }
    payload.update(overrides)
    return payload


def count_profiles(db_session: Session) -> int:
    return db_session.scalar(select(func.count()).select_from(Profile))


def register_in_auth(fake: FakeSupabaseAdmin, profile: Profile) -> None:
    """Un perfil de la fábrica también existe en Auth, como en producción."""
    fake.users[profile.id] = {"email": profile.email, "banned": not profile.is_active}


# ---------------------------------------------------------------------------
# Permisos — RF-01-03 CA-2, RF-01-04 CA-3
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/users"),
        ("post", "/api/users"),
        ("patch", f"/api/users/{uuid.uuid4()}"),
    ],
)
def test_users_endpoints_as_inspector_return_403(
    client: TestClient, as_user: Callable[..., Profile], method: str, path: str
) -> None:
    """RN-10: la gestión de usuarios es solo del Administrador; el inspector recibe 403."""
    as_user(UserRole.INSPECTOR)

    response = client.request(method, path, json={"is_active": False, **user_payload()})

    assert response.status_code == 403


def test_create_user_as_inspector_does_not_touch_auth(
    client: TestClient, as_user: Callable[..., Profile], fake_supabase_admin: FakeSupabaseAdmin
) -> None:
    as_user(UserRole.INSPECTOR)

    client.post("/api/users", json=user_payload())

    assert fake_supabase_admin.users == {}


def test_list_users_without_token_returns_401(client: TestClient) -> None:
    """RN-10: sin token → 401."""
    response = client.get("/api/users")

    assert response.status_code == 401


def test_list_users_with_admin_token_returns_200(client: TestClient, admin_token: str) -> None:
    """Con la auth real de T-05, no solo con `as_user`."""
    response = client.get("/api/users", headers={"Authorization": f"Bearer {admin_token}"})

    assert response.status_code == 200


def test_list_users_with_inspector_token_returns_403(
    client: TestClient, inspector_token: str
) -> None:
    """AUTH §5 / RN-10: inspector contra `/api/users` → 403."""
    response = client.get("/api/users", headers={"Authorization": f"Bearer {inspector_token}"})

    assert response.status_code == 403


# ---------------------------------------------------------------------------
# GET /api/users — RF-01-05 CA-1
# ---------------------------------------------------------------------------


def test_list_users_includes_inactive_ordered_by_name(
    client: TestClient, as_user: Callable[..., Profile], make_profile: Callable[..., Profile]
) -> None:
    admin = as_user(UserRole.ADMIN, full_name="Beatriz Admin")
    make_profile(full_name="Carlos Inactivo", is_active=False)
    make_profile(full_name="Ana Inspectora")

    response = client.get("/api/users")

    assert response.status_code == 200
    body = response.json()
    assert [user["full_name"] for user in body] == [
        "Ana Inspectora",
        "Beatriz Admin",
        "Carlos Inactivo",
    ]
    assert body[1] == {
        "id": str(admin.id),
        "full_name": "Beatriz Admin",
        "email": admin.email,
        "role": "admin",
        "is_active": True,
        "created_at": body[1]["created_at"],
    }
    assert body[2]["is_active"] is False


# ---------------------------------------------------------------------------
# POST /api/users — RF-01-04
# ---------------------------------------------------------------------------


def test_create_user_valid_data_returns_201_and_creates_auth_user_and_profile(
    client: TestClient,
    as_user: Callable[..., Profile],
    db_session: Session,
    fake_supabase_admin: FakeSupabaseAdmin,
) -> None:
    as_user(UserRole.ADMIN)

    response = client.post("/api/users", json=user_payload())

    assert response.status_code == 201
    body = response.json()
    user_id = uuid.UUID(body["id"])
    assert body["role"] == "inspector"
    assert body["is_active"] is True
    assert "password" not in body
    # Mismo id en Auth y en `profiles` (AUTH §3)
    assert fake_supabase_admin.users[user_id]["email"] == "juan@example.com"
    profile = db_session.get(Profile, user_id)
    assert profile is not None
    assert profile.full_name == "Juan Inspector"


def test_create_user_new_user_can_use_the_api_immediately(
    client: TestClient, as_user: Callable[..., Profile], make_token: Callable[..., str]
) -> None:
    """RF-01-04 CA-2: con un token de Supabase para ese usuario, `/api/me` lo reconoce."""
    as_user(UserRole.ADMIN)
    user_id = client.post("/api/users", json=user_payload(role="admin")).json()["id"]
    app.dependency_overrides.pop(get_current_user, None)

    response = client.get(
        "/api/me", headers={"Authorization": f"Bearer {make_token(uuid.UUID(user_id))}"}
    )

    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_create_user_normalizes_email_and_name(
    client: TestClient, as_user: Callable[..., Profile]
) -> None:
    as_user(UserRole.ADMIN)

    response = client.post(
        "/api/users", json=user_payload(email="  Juan@Example.COM ", full_name="  Juan  ")
    )

    assert response.status_code == 201
    assert response.json()["email"] == "juan@example.com"
    assert response.json()["full_name"] == "Juan"


def test_create_user_duplicate_email_returns_409_without_touching_auth(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    db_session: Session,
) -> None:
    """RF-01-04 CA-1: el correo es único, sin distinguir mayúsculas."""
    as_user(UserRole.ADMIN)
    make_profile(email="Juan@example.com")
    before = count_profiles(db_session)

    response = client.post("/api/users", json=user_payload(email="juan@EXAMPLE.com"))

    assert response.status_code == 409
    assert response.json() == {"detail": "Ya existe un usuario con ese correo."}
    assert fake_supabase_admin.users == {}
    assert count_profiles(db_session) == before


@pytest.mark.parametrize(
    "overrides",
    [
        {"email": "no-es-un-correo"},
        {"email": ""},
        {"full_name": "   "},
        {"role": "superuser"},
        {"password": "1234567"},
        {"password": "x" * 73},
        {"is_active": False},
    ],
    ids=["correo", "correo-vacio", "nombre-vacio", "rol", "clave-corta", "clave-larga", "extra"],
)
def test_create_user_invalid_data_returns_422(
    client: TestClient,
    as_user: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    overrides: dict[str, Any],
) -> None:
    as_user(UserRole.ADMIN)

    response = client.post("/api/users", json=user_payload(**overrides))

    assert response.status_code == 422
    assert fake_supabase_admin.users == {}


def test_create_user_auth_fails_does_not_create_profile(
    client: TestClient,
    as_user: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    db_session: Session,
) -> None:
    as_user(UserRole.ADMIN)
    before = count_profiles(db_session)
    fake_supabase_admin.fail_next_create = True

    with pytest.raises(RuntimeError):
        client.post("/api/users", json=user_payload())

    assert count_profiles(db_session) == before


def test_create_user_profile_insert_fails_deletes_auth_user(
    db_session: Session,
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AUTH §3 (compensación): si falla el insert del perfil, se borra el usuario de Auth."""
    taken_id = make_profile().id

    def create_with_taken_id(email: str, password: str) -> uuid.UUID:
        # Supabase devuelve un id que ya tiene perfil: el insert viola la llave primaria
        fake_supabase_admin.users[taken_id] = {"email": email, "banned": False}
        return taken_id

    monkeypatch.setattr(fake_supabase_admin, "create_user", create_with_taken_id)
    data = UserCreate(**user_payload())

    with pytest.raises(IntegrityError):
        users_service.create_user(db_session, fake_supabase_admin, data)

    assert taken_id not in fake_supabase_admin.users


def test_create_user_failed_compensation_keeps_original_error(
    db_session: Session,
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    taken_id = make_profile().id
    monkeypatch.setattr(fake_supabase_admin, "create_user", lambda email, password: taken_id)

    def delete_fails(user_id: uuid.UUID) -> None:
        raise RuntimeError("Supabase no responde")

    monkeypatch.setattr(fake_supabase_admin, "delete_user", delete_fails)

    with pytest.raises(IntegrityError):
        users_service.create_user(db_session, fake_supabase_admin, UserCreate(**user_payload()))


# ---------------------------------------------------------------------------
# PATCH /api/users/{id} — RF-01-05 CA-2
# ---------------------------------------------------------------------------


def test_deactivate_user_marks_inactive_and_bans_in_auth(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
) -> None:
    as_user(UserRole.ADMIN)
    inspector = make_profile()
    register_in_auth(fake_supabase_admin, inspector)

    response = client.patch(f"/api/users/{inspector.id}", json={"is_active": False})

    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert fake_supabase_admin.users[inspector.id]["banned"] is True


def test_deactivated_user_token_returns_403(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_profile: Callable[..., Profile],
    make_token: Callable[..., str],
    fake_supabase_admin: FakeSupabaseAdmin,
) -> None:
    """RF-01-01 CA-3: un token emitido antes de desactivarlo deja de servir de inmediato."""
    as_user(UserRole.ADMIN)
    inspector = make_profile()
    register_in_auth(fake_supabase_admin, inspector)
    token = make_token(inspector.id)
    client.patch(f"/api/users/{inspector.id}", json={"is_active": False})
    app.dependency_overrides.pop(get_current_user, None)

    response = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403


def test_reactivate_user_marks_active_and_lifts_ban(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
) -> None:
    as_user(UserRole.ADMIN)
    inspector = make_profile(is_active=False)
    register_in_auth(fake_supabase_admin, inspector)

    response = client.patch(f"/api/users/{inspector.id}", json={"is_active": True})

    assert response.status_code == 200
    assert response.json()["is_active"] is True
    assert fake_supabase_admin.users[inspector.id]["banned"] is False


def test_deactivate_self_returns_400(
    client: TestClient, as_user: Callable[..., Profile], fake_supabase_admin: FakeSupabaseAdmin
) -> None:
    """RF-01-05 CA-2: el administrador no puede desactivarse a sí mismo."""
    admin = as_user(UserRole.ADMIN)
    register_in_auth(fake_supabase_admin, admin)

    response = client.patch(f"/api/users/{admin.id}", json={"is_active": False})

    assert response.status_code == 400
    assert response.json() == {"detail": "No puede desactivar su propio usuario."}
    assert fake_supabase_admin.users[admin.id]["banned"] is False


def test_update_user_same_state_resyncs_auth(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
) -> None:
    """Si Auth quedó bloqueado y el perfil activo (un fallo a medias), repetir el PATCH los
    vuelve a poner de acuerdo."""
    as_user(UserRole.ADMIN)
    inspector = make_profile()
    register_in_auth(fake_supabase_admin, inspector)
    fake_supabase_admin.users[inspector.id]["banned"] = True

    response = client.patch(f"/api/users/{inspector.id}", json={"is_active": True})

    assert response.status_code == 200
    assert response.json()["is_active"] is True
    assert fake_supabase_admin.users[inspector.id]["banned"] is False


def test_update_user_unknown_id_returns_404(
    client: TestClient, as_user: Callable[..., Profile]
) -> None:
    as_user(UserRole.ADMIN)

    response = client.patch(f"/api/users/{uuid.uuid4()}", json={"is_active": False})

    assert response.status_code == 404


@pytest.mark.parametrize(
    "body",
    [{}, {"is_active": None}, {"is_active": False, "role": "admin"}],
    ids=["vacio", "nulo", "rol"],
)
def test_update_user_invalid_body_returns_422(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_profile: Callable[..., Profile],
    body: dict[str, Any],
) -> None:
    """El rol no se cambia desde la API (MOD-01, fuera de alcance)."""
    as_user(UserRole.ADMIN)
    inspector = make_profile()

    response = client.patch(f"/api/users/{inspector.id}", json=body)

    assert response.status_code == 422


def test_deactivate_user_auth_fails_keeps_profile_active(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Si Supabase no bloquea al usuario, el perfil no se toca: quedan de acuerdo."""
    as_user(UserRole.ADMIN)
    inspector = make_profile()

    def ban_fails(user_id: uuid.UUID, banned: bool) -> None:
        raise RuntimeError("Supabase no responde")

    monkeypatch.setattr(fake_supabase_admin, "set_banned", ban_fails)

    with pytest.raises(RuntimeError):
        client.patch(f"/api/users/{inspector.id}", json={"is_active": False})

    db_session.expire_all()
    assert db_session.get(Profile, inspector.id).is_active is True


def test_create_user_concurrent_same_email_returns_409_and_deletes_auth_user(
    db_session: Session,
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Dos administradores crean el mismo correo a la vez: el índice único decide (CA-1)."""
    create_in_auth = fake_supabase_admin.create_user

    def other_admin_wins(email: str, password: str) -> uuid.UUID:
        # Mientras Supabase crea el usuario, otra petición guarda un perfil con ese correo
        make_profile(email=email)
        return create_in_auth(email, password)

    monkeypatch.setattr(fake_supabase_admin, "create_user", other_admin_wins)

    with pytest.raises(ConflictError):
        users_service.create_user(db_session, fake_supabase_admin, UserCreate(**user_payload()))

    assert fake_supabase_admin.users == {}


def test_deactivate_user_commit_fails_lifts_the_ban(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Si el perfil no se puede guardar después de bloquear en Auth, el bloqueo se deshace."""
    as_user(UserRole.ADMIN)
    inspector = make_profile()
    register_in_auth(fake_supabase_admin, inspector)

    def commit_fails() -> None:
        raise RuntimeError("Se cayó la conexión")

    monkeypatch.setattr(db_session, "commit", commit_fails)

    with pytest.raises(RuntimeError):
        client.patch(f"/api/users/{inspector.id}", json={"is_active": False})

    assert fake_supabase_admin.users[inspector.id]["banned"] is False


def test_deactivate_user_commit_and_unban_fail_keeps_original_error(
    client: TestClient,
    as_user: Callable[..., Profile],
    make_profile: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    as_user(UserRole.ADMIN)
    inspector = make_profile()
    register_in_auth(fake_supabase_admin, inspector)
    ban = fake_supabase_admin.set_banned

    def only_first_ban_works(user_id: uuid.UUID, banned: bool) -> None:
        if not banned:
            raise RuntimeError("Supabase no responde")
        ban(user_id, banned)

    def commit_fails() -> None:
        raise ValueError("Se cayó la conexión")

    monkeypatch.setattr(fake_supabase_admin, "set_banned", only_first_ban_works)
    monkeypatch.setattr(db_session, "commit", commit_fails)

    with pytest.raises(ValueError):
        client.patch(f"/api/users/{inspector.id}", json={"is_active": False})


def test_create_user_commit_fails_deletes_auth_user(
    db_session: Session,
    fake_supabase_admin: FakeSupabaseAdmin,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """La compensación cubre también el `commit` final."""

    def commit_fails() -> None:
        raise RuntimeError("Se cayó la conexión")

    monkeypatch.setattr(db_session, "commit", commit_fails)

    with pytest.raises(RuntimeError):
        users_service.create_user(db_session, fake_supabase_admin, UserCreate(**user_payload()))

    assert fake_supabase_admin.users == {}


def auth_user_without_profile(
    fake: FakeSupabaseAdmin, monkeypatch: pytest.MonkeyPatch, email: str | None
) -> dict[str, Any]:
    """Supabase ya tiene el correo (`email_exists`) y el doble sabe buscarlo y cambiar su
    contraseña. Devuelve lo que se le pidió a Supabase."""
    calls: dict[str, Any] = {"orphan_id": uuid.uuid4()}

    def create_conflict(email: str, password: str) -> uuid.UUID:
        raise ConflictError("Ya existe un usuario con ese correo.")

    def find_user_id(search: str) -> uuid.UUID | None:
        return calls["orphan_id"] if search == email else None

    def set_password(user_id: uuid.UUID, password: str) -> None:
        calls["password"] = (user_id, password)

    monkeypatch.setattr(fake, "create_user", create_conflict, raising=False)
    monkeypatch.setattr(fake, "find_user_id", find_user_id, raising=False)
    monkeypatch.setattr(fake, "set_password", set_password, raising=False)
    fake.users[calls["orphan_id"]] = {"email": email, "banned": False}
    return calls


def test_create_user_existing_auth_user_without_profile_is_adopted(
    client: TestClient,
    as_user: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Un alta anterior que se cortó dejó el usuario en Auth sin perfil: el reintento lo
    completa en lugar de responder 409 para siempre."""
    as_user(UserRole.ADMIN)
    calls = auth_user_without_profile(fake_supabase_admin, monkeypatch, "juan@example.com")

    response = client.post("/api/users", json=user_payload())

    assert response.status_code == 201
    assert response.json()["id"] == str(calls["orphan_id"])
    assert calls["password"] == (calls["orphan_id"], "temporal-123")


def test_create_user_adopted_auth_user_is_not_deleted_on_failure(
    db_session: Session,
    fake_supabase_admin: FakeSupabaseAdmin,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """La compensación solo borra lo que creó esta petición."""
    calls = auth_user_without_profile(fake_supabase_admin, monkeypatch, "juan@example.com")

    def commit_fails() -> None:
        raise RuntimeError("Se cayó la conexión")

    monkeypatch.setattr(db_session, "commit", commit_fails)

    with pytest.raises(RuntimeError):
        users_service.create_user(db_session, fake_supabase_admin, UserCreate(**user_payload()))

    assert calls["orphan_id"] in fake_supabase_admin.users


def test_create_user_conflict_but_not_found_in_auth_returns_409(
    client: TestClient,
    as_user: Callable[..., Profile],
    fake_supabase_admin: FakeSupabaseAdmin,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    as_user(UserRole.ADMIN)
    auth_user_without_profile(fake_supabase_admin, monkeypatch, email=None)

    response = client.post("/api/users", json=user_payload())

    assert response.status_code == 409

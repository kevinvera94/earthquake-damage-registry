"""Cliente de la Admin API (AUTH §3): peticiones que arma y errores de Supabase que traduce.
Sin red: `urlopen` se sustituye por un doble."""

import io
import json
import urllib.error
import urllib.request
import uuid
from typing import Any

import pytest

from app.errors import BusinessRuleError, ConflictError, NotFoundError
from app.supabase_admin import SupabaseAdminApi, SupabaseError, get_supabase_admin

BASE = "https://edr-test.supabase.invalid"


class FakeResponse:
    def __init__(self, body: dict[str, Any] | None) -> None:
        self._raw = json.dumps(body).encode() if body is not None else b""

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


@pytest.fixture
def requests(monkeypatch: pytest.MonkeyPatch) -> list[urllib.request.Request]:
    """Guarda cada petición y responde con un usuario de Auth."""
    sent: list[urllib.request.Request] = []

    def fake_urlopen(request: urllib.request.Request, timeout: int) -> FakeResponse:
        sent.append(request)
        return FakeResponse({"id": str(uuid.UUID(int=1))})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return sent


def supabase_rejects(monkeypatch: pytest.MonkeyPatch, status: int, body: bytes) -> None:
    def fake_urlopen(request: urllib.request.Request, timeout: int) -> FakeResponse:
        raise urllib.error.HTTPError(request.full_url, status, "error", {}, io.BytesIO(body))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)


def test_create_user_sends_confirmed_email_with_service_key(
    requests: list[urllib.request.Request],
) -> None:
    """RF-01-04 CA-2: correo ya confirmado, para que entre de inmediato."""
    api = SupabaseAdminApi(BASE, "llave-de-prueba")

    user_id = api.create_user("ana@example.com", "temporal-123")

    assert user_id == uuid.UUID(int=1)
    request = requests[0]
    assert request.get_method() == "POST"
    assert request.full_url == f"{BASE}/auth/v1/admin/users"
    assert request.get_header("Authorization") == "Bearer llave-de-prueba"
    assert json.loads(request.data) == {
        "email": "ana@example.com",
        "password": "temporal-123",
        "email_confirm": True,
    }


@pytest.mark.parametrize(("banned", "duration"), [(True, "876000h"), (False, "none")])
def test_set_banned_sends_ban_duration(
    requests: list[urllib.request.Request], banned: bool, duration: str
) -> None:
    """AUTH §3: desactivar bloquea el inicio de sesión; reactivar lo levanta."""
    user_id = uuid.uuid4()

    SupabaseAdminApi(BASE, "llave").set_banned(user_id, banned)

    assert requests[0].get_method() == "PUT"
    assert requests[0].full_url == f"{BASE}/auth/v1/admin/users/{user_id}"
    assert json.loads(requests[0].data) == {"ban_duration": duration}


@pytest.mark.parametrize("error_code", ["email_exists", "user_already_exists"])
def test_create_user_existing_email_raises_conflict(
    monkeypatch: pytest.MonkeyPatch, error_code: str
) -> None:
    """RF-01-04 CA-1: el correo existe en Auth aunque no tenga perfil."""
    supabase_rejects(monkeypatch, 422, json.dumps({"error_code": error_code}).encode())

    with pytest.raises(ConflictError):
        SupabaseAdminApi(BASE, "llave").create_user("ana@example.com", "temporal-123")


def test_create_user_weak_password_raises_business_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    supabase_rejects(monkeypatch, 422, b'{"error_code": "weak_password"}')

    with pytest.raises(BusinessRuleError):
        SupabaseAdminApi(BASE, "llave").create_user("ana@example.com", "123456")


@pytest.mark.parametrize("body", [b'{"error_code": "unexpected_failure"}', b"<html>"])
def test_create_user_other_errors_keep_status_and_body(
    monkeypatch: pytest.MonkeyPatch, body: bytes
) -> None:
    """Un rechazo desconocido no se oculta: conserva el motivo para el log o el script."""
    supabase_rejects(monkeypatch, 500, body)

    with pytest.raises(SupabaseError) as raised:
        SupabaseAdminApi(BASE, "llave").create_user("ana@example.com", "temporal-123")

    assert raised.value.status == 500
    assert raised.value.body == body.decode()
    assert body.decode() in str(raised.value)


def test_set_banned_unknown_auth_user_raises_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un perfil sin usuario en Auth no termina en un 500."""
    supabase_rejects(monkeypatch, 404, b'{"error_code": "user_not_found"}')

    with pytest.raises(NotFoundError):
        SupabaseAdminApi(BASE, "llave").set_banned(uuid.uuid4(), True)


def test_set_banned_other_errors_raise_supabase_error(monkeypatch: pytest.MonkeyPatch) -> None:
    supabase_rejects(monkeypatch, 503, b"")

    with pytest.raises(SupabaseError):
        SupabaseAdminApi(BASE, "llave").set_banned(uuid.uuid4(), True)


def test_set_password_confirms_email(requests: list[urllib.request.Request]) -> None:
    user_id = uuid.uuid4()

    SupabaseAdminApi(BASE, "llave").set_password(user_id, "temporal-123")

    assert requests[0].get_method() == "PUT"
    assert json.loads(requests[0].data) == {"password": "temporal-123", "email_confirm": True}


def test_delete_user_sends_delete(requests: list[urllib.request.Request]) -> None:
    user_id = uuid.uuid4()

    SupabaseAdminApi(BASE, "llave").delete_user(user_id)

    assert requests[0].get_method() == "DELETE"
    assert requests[0].full_url == f"{BASE}/auth/v1/admin/users/{user_id}"


def test_find_user_id_searches_every_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """`create_admin.py`: recorre las páginas hasta encontrar el correo, sin distinguir
    mayúsculas."""
    target = uuid.uuid4()
    pages = {
        1: [{"id": str(uuid.uuid4()), "email": f"u{n}@example.com"} for n in range(1000)],
        2: [{"id": str(target), "email": "Admin@Example.com"}],
    }

    def fake_urlopen(request: urllib.request.Request, timeout: int) -> FakeResponse:
        page = int(request.full_url.split("page=")[1].split("&")[0])
        return FakeResponse({"users": pages.get(page, [])})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    api = SupabaseAdminApi(BASE, "llave")

    assert api.find_user_id("admin@example.com") == target
    assert api.find_user_id("nadie@example.com") is None


def test_get_supabase_admin_uses_settings() -> None:
    api = get_supabase_admin()

    assert isinstance(api, SupabaseAdminApi)

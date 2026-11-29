"""RF-01-01 y RF-01-03: verificación del JWT de Supabase y roles (AUTH §2 y §5, RN-10)."""

import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app import auth
from app.config import settings
from app.enums import UserRole
from app.errors import PermissionDeniedError
from app.models import Profile

SHARED_SECRET = "secreto-de-prueba-de-al-menos-32-bytes"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _claims(subject: uuid.UUID) -> dict[str, Any]:
    """Claims válidos de Supabase, para tokens firmados fuera de `make_token`."""
    return {
        "sub": str(subject),
        "aud": "authenticated",
        "iss": f"{settings.supabase_url}/auth/v1",
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }


# ---------------------------------------------------------------------------
# GET /api/me con token válido
# ---------------------------------------------------------------------------


def test_me_with_inspector_token_returns_profile(
    client: TestClient, make_profile: Callable[..., Profile], make_token: Callable[..., str]
) -> None:
    """RF-01-01: el perfil sale de `profiles` con el `sub` del token."""
    profile = make_profile(role=UserRole.INSPECTOR, full_name="Ana Inspectora")

    response = client.get("/api/me", headers=_auth(make_token(profile.id)))

    assert response.status_code == 200
    assert response.json() == {
        "id": str(profile.id),
        "full_name": "Ana Inspectora",
        "email": profile.email,
        "role": "inspector",
    }


def test_me_with_admin_token_returns_admin_role(client: TestClient, admin_token: str) -> None:
    response = client.get("/api/me", headers=_auth(admin_token))

    assert response.status_code == 200
    assert response.json()["role"] == "admin"


# ---------------------------------------------------------------------------
# 401: sin token o token inválido (RF-01-03 CA-2)
# ---------------------------------------------------------------------------


def test_me_without_token_returns_401(client: TestClient) -> None:
    """AUTH §5: sin token → 401."""
    response = client.get("/api/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert "detail" in response.json()


def test_me_with_other_scheme_returns_401(client: TestClient, inspector_token: str) -> None:
    response = client.get("/api/me", headers={"Authorization": f"Basic {inspector_token}"})

    assert response.status_code == 401


def test_me_with_malformed_token_returns_401(client: TestClient) -> None:
    response = client.get("/api/me", headers=_auth("no-es-un-jwt"))

    assert response.status_code == 401


def test_me_with_invalid_signature_returns_401(
    client: TestClient, make_profile: Callable[..., Profile]
) -> None:
    """AUTH §5: token firmado con otra llave → 401."""
    other_key = ec.generate_private_key(ec.SECP256R1())
    token = jwt.encode(_claims(make_profile().id), other_key, algorithm="ES256")

    response = client.get("/api/me", headers=_auth(token))

    assert response.status_code == 401


@pytest.mark.parametrize(
    "claims",
    [
        pytest.param({"exp": datetime.now(timezone.utc) - timedelta(minutes=1)}, id="vencido"),
        pytest.param({"aud": "anon"}, id="otra-audiencia"),
        pytest.param({"iss": "https://otro.supabase.co/auth/v1"}, id="otro-emisor"),
        pytest.param({"sub": "no-es-uuid"}, id="sub-invalido"),
    ],
)
def test_me_with_invalid_claims_returns_401(
    client: TestClient,
    make_profile: Callable[..., Profile],
    make_token: Callable[..., str],
    claims: dict[str, Any],
) -> None:
    token = make_token(make_profile().id, **claims)

    response = client.get("/api/me", headers=_auth(token))

    assert response.status_code == 401


def test_me_with_hs256_token_in_jwks_mode_returns_401(
    client: TestClient, make_profile: Callable[..., Profile]
) -> None:
    """Sin `SUPABASE_JWT_SECRET` solo se aceptan firmas asimétricas: un token HS256 no puede
    hacerse pasar por uno de Supabase."""
    token = jwt.encode(_claims(make_profile().id), SHARED_SECRET, algorithm="HS256")

    response = client.get("/api/me", headers=_auth(token))

    assert response.status_code == 401


# ---------------------------------------------------------------------------
# 403: perfil inexistente o desactivado
# ---------------------------------------------------------------------------


def test_me_with_inactive_user_returns_403(client: TestClient, inactive_token: str) -> None:
    """AUTH §5 / RF-01-05 CA-3: usuario desactivado → 403 aunque su token siga vigente."""
    response = client.get("/api/me", headers=_auth(inactive_token))

    assert response.status_code == 403


def test_me_without_profile_returns_403(client: TestClient, make_token: Callable[..., str]) -> None:
    """Usuario de Supabase Auth sin fila en `profiles` → 403 (AUTH §2.3)."""
    response = client.get("/api/me", headers=_auth(make_token(uuid.uuid4())))

    assert response.status_code == 403


# ---------------------------------------------------------------------------
# Modo HS256, caída del JWKS y endpoints protegidos
# ---------------------------------------------------------------------------


def test_me_with_shared_secret_mode_accepts_hs256(
    client: TestClient, make_profile: Callable[..., Profile], monkeypatch: pytest.MonkeyPatch
) -> None:
    """AUTH §2: con `SUPABASE_JWT_SECRET` se verifica con el secreto compartido."""
    monkeypatch.setattr(settings, "supabase_jwt_secret", SHARED_SECRET)
    token = jwt.encode(_claims(make_profile().id), SHARED_SECRET, algorithm="HS256")

    response = client.get("/api/me", headers=_auth(token))

    assert response.status_code == 200


def test_me_with_shared_secret_mode_rejects_es256(
    client: TestClient, inspector_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "supabase_jwt_secret", SHARED_SECRET)

    response = client.get("/api/me", headers=_auth(inspector_token))

    assert response.status_code == 401


def test_me_when_jwks_unreachable_returns_503(
    client: TestClient, inspector_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Si Supabase no responde, el token no es el problema: 503 para que el cliente reintente."""

    class _DownJWKSClient:
        def get_signing_key_from_jwt(self, token: str) -> None:
            raise jwt.PyJWKClientConnectionError("sin red")

    monkeypatch.setattr(auth, "get_jwks_client", lambda: _DownJWKSClient())

    response = client.get("/api/me", headers=_auth(inspector_token))

    assert response.status_code == 503


def test_private_endpoint_without_token_returns_401(client: TestClient) -> None:
    """RF-01-03 CA-2: los endpoints de los módulos quedan protegidos por la misma dependencia."""
    response = client.get("/api/buildings/lookup", params={"cadastral_code": "123"})

    assert response.status_code == 401


def test_private_endpoint_with_valid_token_passes_auth(
    client: TestClient, inspector_token: str
) -> None:
    """Con token válido la petición llega al servicio: 404 porque la edificación no existe."""
    response = client.get(
        "/api/buildings/lookup", params={"cadastral_code": "123"}, headers=_auth(inspector_token)
    )

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# require_admin (RN-10)
# ---------------------------------------------------------------------------


def test_require_admin_with_inspector_raises_403(make_profile: Callable[..., Profile]) -> None:
    """AUTH §5: un inspector no pasa `require_admin`. `/api/users` llega con T-13a."""
    with pytest.raises(PermissionDeniedError):
        auth.require_admin(make_profile(role=UserRole.INSPECTOR))


def test_require_admin_with_admin_returns_profile(make_profile: Callable[..., Profile]) -> None:
    admin = make_profile(role=UserRole.ADMIN)

    assert auth.require_admin(admin) is admin

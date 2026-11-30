"""Cliente de la Admin API de Supabase Auth (AUTH §3). Solo el backend la usa: requiere
`SUPABASE_SERVICE_ROLE_KEY`, que nunca sale de este servidor.

Lo usan la gestión de usuarios (T-13a) y `scripts/create_admin.py` (RF-01-06). Las pruebas lo
sustituyen por un doble en memoria (`fake_supabase_admin`, TESTING §2.2): sin red.
"""

import json
import urllib.error
import urllib.request
import uuid
from typing import Any, Protocol

from app.config import settings
from app.errors import BusinessRuleError, ConflictError

# Usuarios por página al buscar en la Admin API. Muy por encima de los usuarios del proyecto
_PER_PAGE = 1000
# Bloqueo "permanente" (100 años) de un usuario desactivado; "none" lo levanta (AUTH §3)
_BAN_FOREVER = "876000h"
_NO_BAN = "none"
# Códigos de error de Supabase Auth al crear un usuario
_EMAIL_EXISTS_CODES = {"email_exists", "user_already_exists"}
_WEAK_PASSWORD_CODE = "weak_password"


class AdminApi(Protocol):
    """Lo que la gestión de usuarios necesita de la Admin API."""

    def create_user(self, email: str, password: str) -> uuid.UUID: ...

    def set_banned(self, user_id: uuid.UUID, banned: bool) -> None: ...

    def delete_user(self, user_id: uuid.UUID) -> None: ...


class SupabaseAdminApi:
    """Cliente mínimo de `/auth/v1/admin/users` con la librería estándar."""

    def __init__(self, supabase_url: str, service_role_key: str) -> None:
        self._base = f"{supabase_url.rstrip('/')}/auth/v1/admin/users"
        self._headers = {
            "apikey": service_role_key,
            "Authorization": f"Bearer {service_role_key}",
            "Content-Type": "application/json",
        }

    def _request(self, method: str, url: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(url, data=data, headers=self._headers, method=method)
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310 (URL fija)
            raw = response.read()
        return json.loads(raw) if raw else None

    def find_user_id(self, email: str) -> uuid.UUID | None:
        """Id del usuario de Auth con ese correo, o `None`. Lo usa `create_admin.py`."""
        page = 1
        while True:
            result = self._request("GET", f"{self._base}?page={page}&per_page={_PER_PAGE}")
            users = result.get("users", [])
            for user in users:
                if (user.get("email") or "").lower() == email.lower():
                    return uuid.UUID(user["id"])
            if len(users) < _PER_PAGE:
                return None
            page += 1

    def create_user(self, email: str, password: str) -> uuid.UUID:
        """Crea el usuario con el correo ya confirmado: puede entrar de inmediato (RF-01-04
        CA-2). Traduce los rechazos conocidos de Supabase a errores de dominio."""
        body = {"email": email, "password": password, "email_confirm": True}
        try:
            return uuid.UUID(self._request("POST", self._base, body)["id"])
        except urllib.error.HTTPError as exc:
            error_code = _error_code(exc)
            if error_code in _EMAIL_EXISTS_CODES:
                raise ConflictError("Ya existe un usuario con ese correo.") from exc
            if error_code == _WEAK_PASSWORD_CODE:
                raise BusinessRuleError(
                    "La contraseña no cumple los requisitos de seguridad. Use una más larga."
                ) from exc
            raise

    def set_banned(self, user_id: uuid.UUID, banned: bool) -> None:
        """Bloquea o desbloquea el inicio de sesión del usuario en Supabase (RF-01-01 CA-3)."""
        duration = _BAN_FOREVER if banned else _NO_BAN
        self._request("PUT", f"{self._base}/{user_id}", {"ban_duration": duration})

    def delete_user(self, user_id: uuid.UUID) -> None:
        self._request("DELETE", f"{self._base}/{user_id}")


def _error_code(exc: urllib.error.HTTPError) -> str | None:
    """`error_code` del cuerpo de la respuesta de Supabase (`None` si no es JSON)."""
    try:
        return json.loads(exc.read() or b"{}").get("error_code")
    except (ValueError, AttributeError):
        return None


def get_supabase_admin() -> SupabaseAdminApi:
    """Dependencia de FastAPI. Las pruebas la sobrescriben con `fake_supabase_admin`."""
    return SupabaseAdminApi(settings.supabase_url, settings.supabase_service_role_key)

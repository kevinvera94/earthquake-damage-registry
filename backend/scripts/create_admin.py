"""Crea el Administrador inicial (RF-01-06, AUTH §3). Idempotente: se puede correr varias veces.

Uso, desde `backend/` y con `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`, `SUPABASE_URL`,
`SUPABASE_SERVICE_ROLE_KEY` y `DATABASE_URL` en el entorno o en `backend/.env`:

    python -m scripts.create_admin

1. Si ya hay un perfil con ese correo, no hace nada
2. Si no, busca el usuario en Supabase Auth y, si tampoco existe, lo crea con el correo ya
   confirmado (puede iniciar sesión de inmediato, RF-01-04 CA-2)
3. Inserta el perfil con rol Administrador y el mismo `id`. Si el insert falla y el usuario de
   Auth lo creó este script, lo borra (compensación, AUTH §3)

Sin credenciales en el código (RF-01-06 CA-1). Nunca imprime la contraseña ni la llave.
"""

import json
import sys
import urllib.error
import urllib.request
import uuid
from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.enums import UserRole
from app.models import Profile

# Usuarios por página al buscar en la Admin API. Muy por encima de los usuarios del proyecto
_PER_PAGE = 1000


class AdminApi(Protocol):
    """Lo que el script necesita de la Admin API de Supabase. Las pruebas usan un doble."""

    def find_user_id(self, email: str) -> uuid.UUID | None: ...

    def create_user(self, email: str, password: str) -> uuid.UUID: ...

    def delete_user(self, user_id: uuid.UUID) -> None: ...


class SupabaseAdminApi:
    """Cliente mínimo de la Admin API (`/auth/v1/admin/users`) con la librería estándar."""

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
        body = {"email": email, "password": password, "email_confirm": True}
        return uuid.UUID(self._request("POST", self._base, body)["id"])

    def delete_user(self, user_id: uuid.UUID) -> None:
        self._request("DELETE", f"{self._base}/{user_id}")


def ensure_admin(
    db: Session, api: AdminApi, email: str, password: str, full_name: str
) -> tuple[Profile, bool]:
    """Devuelve el perfil del administrador y si lo creó en esta ejecución."""
    email = email.strip().lower()
    # Sin distinguir mayúsculas: un perfil guardado como "Admin@..." también cuenta
    existing = db.scalar(select(Profile).where(func.lower(Profile.email) == email))
    if existing is not None:
        return existing, False

    user_id = api.find_user_id(email)
    created_in_auth = user_id is None
    if user_id is None:
        user_id = api.create_user(email, password)

    profile = Profile(id=user_id, email=email, full_name=full_name.strip(), role=UserRole.ADMIN)
    try:
        db.add(profile)
        db.commit()
    except Exception:
        db.rollback()
        if created_in_auth:
            try:
                api.delete_user(user_id)
            except Exception:
                # No ocultar el error original: avisar que el usuario quedó huérfano en Auth
                print(
                    f"No se pudo borrar el usuario {user_id} de Supabase Auth: bórrelo a mano.",
                    file=sys.stderr,
                )
        raise
    return profile, True


def main() -> int:
    missing = [
        name
        for name, value in (
            ("ADMIN_EMAIL", settings.admin_email),
            ("ADMIN_PASSWORD", settings.admin_password),
            ("ADMIN_NAME", settings.admin_name),
            ("SUPABASE_SERVICE_ROLE_KEY", settings.supabase_service_role_key),
        )
        if not value
    ]
    if missing:
        print(f"Faltan variables de entorno: {', '.join(missing)}", file=sys.stderr)
        return 1

    api = SupabaseAdminApi(settings.supabase_url, settings.supabase_service_role_key)
    try:
        with SessionLocal() as db:
            profile, created = ensure_admin(
                db, api, settings.admin_email, settings.admin_password, settings.admin_name
            )
    except urllib.error.HTTPError as exc:
        # El cuerpo trae el motivo de Supabase (p. ej. contraseña débil); no trae secretos
        print(
            f"Supabase respondió {exc.code}: {exc.read().decode(errors='replace')}", file=sys.stderr
        )
        return 1
    except urllib.error.URLError as exc:
        print(f"No fue posible conectar con Supabase: {exc.reason}", file=sys.stderr)
        return 1

    if created:
        print(f"Administrador creado: {profile.email} ({profile.id})")
        return 0
    if profile.role != UserRole.ADMIN or not profile.is_active:
        print(
            f"El correo {profile.email} ya tiene un perfil que no es un administrador activo "
            f"(rol {profile.role}, activo: {profile.is_active}). No se cambió nada.",
            file=sys.stderr,
        )
        return 1
    print(f"Ya existía el administrador {profile.email}. Sin cambios.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

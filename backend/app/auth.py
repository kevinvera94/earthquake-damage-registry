"""Dependencias de autenticación y autorización (AUTH §2, RF-01-03).

Supabase Auth emite el JWT y el backend lo verifica; el rol y el estado salen de `profiles`
(DEC-006). Dos modos, según `SUPABASE_JWT_SECRET`:
- vacío (producción, ECC P-256): firma verificada con las llaves públicas del JWKS
- con valor: secreto compartido HS256 (proyectos antiguos de Supabase)

Sin token o con token inválido → 401; perfil inexistente o desactivado → 403. Las pruebas de
los demás módulos sobrescriben `get_current_user` con la fixture `as_user(role)` (T-01b).
"""

import uuid
from functools import lru_cache
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.enums import UserRole
from app.errors import PermissionDeniedError
from app.models import Profile

# Supabase emite los tokens de sesión con esta audiencia (AUTH §2)
AUDIENCE = "authenticated"
# Algoritmos de cada modo. Fijarlos impide que un token elija con qué se verifica
_JWKS_ALGORITHMS = ["ES256", "RS256"]
_SECRET_ALGORITHMS = ["HS256"]

# auto_error=False: el 401 lo arma `get_current_user` con el mismo formato que el resto
_bearer = HTTPBearer(auto_error=False)


def _issuer() -> str:
    return f"{settings.supabase_url.rstrip('/')}/auth/v1"


@lru_cache(maxsize=1)
def get_jwks_client() -> jwt.PyJWKClient:
    """Cliente del JWKS de Supabase. Guarda las llaves en caché: no consulta Supabase en cada
    petición. Las pruebas lo sustituyen por la llave de prueba (TESTING §2.2)."""
    return jwt.PyJWKClient(f"{_issuer()}/.well-known/jwks.json", cache_keys=True)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _decode(token: str) -> dict[str, Any]:
    """Verifica firma, `exp`, `aud` e `iss` (AUTH §2) y devuelve los claims."""
    if settings.supabase_jwt_secret:
        key: Any = settings.supabase_jwt_secret
        algorithms = _SECRET_ALGORITHMS
    else:
        key = get_jwks_client().get_signing_key_from_jwt(token).key
        algorithms = _JWKS_ALGORITHMS
    return jwt.decode(
        token,
        key,
        algorithms=algorithms,
        audience=AUDIENCE,
        issuer=_issuer(),
        options={"require": ["exp", "sub", "aud", "iss"]},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Profile:
    """Devuelve el perfil activo del usuario del token (RF-01-03 CA-2)."""
    if credentials is None:
        raise _unauthorized("Inicie sesión para continuar.")
    try:
        claims = _decode(credentials.credentials)
        user_id = uuid.UUID(claims["sub"])
    except jwt.PyJWKClientConnectionError as exc:
        # Supabase no respondió: no es culpa del token, el cliente puede reintentar
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible verificar la sesión. Intente de nuevo en un momento.",
        ) from exc
    except (jwt.PyJWTError, ValueError) as exc:
        raise _unauthorized("La sesión no es válida o venció. Inicie sesión de nuevo.") from exc

    # `sub` del token = `profiles.id` (AUTH §2.3)
    profile = db.get(Profile, user_id)
    if profile is None or not profile.is_active:
        raise PermissionDeniedError("Su usuario no está habilitado. Contacte al administrador.")
    return profile


def require_admin(user: Profile = Depends(get_current_user)) -> Profile:
    """Exige rol Administrador (RN-10). Depende de `get_current_user`."""
    if user.role != UserRole.ADMIN:
        raise PermissionDeniedError("Esta acción requiere el rol Administrador.")
    return user

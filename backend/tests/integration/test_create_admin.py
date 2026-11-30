"""RF-01-06: administrador inicial idempotente con compensación (AUTH §3)."""

import uuid
from collections.abc import Callable

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.enums import UserRole
from app.models import Profile
from scripts.create_admin import ensure_admin


class FakeAdminApi:
    """Doble en memoria de la Admin API (sin red, TESTING §2.3)."""

    def __init__(self, existing: dict[str, uuid.UUID] | None = None) -> None:
        self.users: dict[str, uuid.UUID] = dict(existing or {})
        self.created: list[str] = []
        self.deleted: list[uuid.UUID] = []

    def find_user_id(self, email: str) -> uuid.UUID | None:
        return self.users.get(email)

    def create_user(self, email: str, password: str) -> uuid.UUID:
        user_id = uuid.uuid4()
        self.users[email] = user_id
        self.created.append(email)
        return user_id

    def delete_user(self, user_id: uuid.UUID) -> None:
        self.deleted.append(user_id)


def _profiles(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Profile))


def test_ensure_admin_creates_auth_user_and_admin_profile(db_session: Session) -> None:
    api = FakeAdminApi()

    profile, created = ensure_admin(db_session, api, " Admin@Demo.test ", "clave", " Ana Admin ")

    assert created is True
    assert api.created == ["admin@demo.test"]
    assert profile.id == api.users["admin@demo.test"]
    assert (profile.email, profile.full_name, profile.role) == (
        "admin@demo.test",
        "Ana Admin",
        UserRole.ADMIN,
    )


def test_ensure_admin_twice_does_nothing_the_second_time(db_session: Session) -> None:
    api = FakeAdminApi()
    first, _ = ensure_admin(db_session, api, "admin@demo.test", "clave", "Ana Admin")

    second, created = ensure_admin(db_session, api, "admin@demo.test", "clave", "Ana Admin")

    assert created is False
    assert second.id == first.id
    assert api.created == ["admin@demo.test"]
    assert _profiles(db_session) == 1


def test_ensure_admin_existing_profile_with_other_case_does_nothing(
    db_session: Session, make_profile: Callable[..., Profile]
) -> None:
    existing = make_profile(email="Admin@Demo.test", role=UserRole.ADMIN)
    api = FakeAdminApi()

    profile, created = ensure_admin(db_session, api, "admin@demo.test", "clave", "Ana Admin")

    assert created is False
    assert profile.id == existing.id
    assert api.created == []


def test_ensure_admin_reuses_existing_auth_user(db_session: Session) -> None:
    """Usuario ya creado en Supabase Auth pero sin perfil: se le crea el perfil con su `id`."""
    auth_id = uuid.uuid4()
    api = FakeAdminApi({"admin@demo.test": auth_id})

    profile, created = ensure_admin(db_session, api, "admin@demo.test", "clave", "Ana Admin")

    assert created is True
    assert profile.id == auth_id
    assert api.created == []


def test_ensure_admin_profile_insert_fails_deletes_created_auth_user(
    db_session: Session, make_profile: Callable[..., Profile]
) -> None:
    """AUTH §3: si falla el insert del perfil, se borra el usuario recién creado en Auth."""
    api = FakeAdminApi()
    taken = make_profile()
    # Fuera de la sesión: el choque lo detecta la clave primaria en la BD, no el ORM
    db_session.expunge(taken)
    api.create_user = lambda email, password: taken.id  # type: ignore[method-assign]

    with pytest.raises(IntegrityError):
        ensure_admin(db_session, api, "otro@demo.test", "clave", "Ana Admin")

    assert api.deleted == [taken.id]


def test_ensure_admin_failed_compensation_keeps_original_error(
    db_session: Session, make_profile: Callable[..., Profile]
) -> None:
    """Si borrar el usuario de Auth también falla, se ve el error del insert, no el del borrado."""
    api = FakeAdminApi()
    taken = make_profile()
    db_session.expunge(taken)
    api.create_user = lambda email, password: taken.id  # type: ignore[method-assign]

    def _fail(user_id: uuid.UUID) -> None:
        raise RuntimeError("Admin API caída")

    api.delete_user = _fail  # type: ignore[method-assign]

    with pytest.raises(IntegrityError):
        ensure_admin(db_session, api, "otro@demo.test", "clave", "Ana Admin")


@pytest.fixture
def run_main(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., tuple[int, FakeAdminApi]]:
    """Corre `main()` completo con el doble de la Admin API y una sesión **que se cierra** al
    salir del `with`, como en producción, pero dentro de la transacción de la prueba."""
    from sqlalchemy.orm import sessionmaker

    from scripts import create_admin

    api = FakeAdminApi()
    factory = sessionmaker(
        bind=db_session.connection(), autoflush=False, join_transaction_mode="create_savepoint"
    )
    monkeypatch.setattr(create_admin, "SessionLocal", factory)
    monkeypatch.setattr(create_admin, "SupabaseAdminApi", lambda url, key: api)
    for name, value in {
        "admin_email": "admin@example.com",
        "admin_password": "temporal-123",
        "admin_name": "Admin Demo",
        "supabase_service_role_key": "llave-de-prueba",
    }.items():
        monkeypatch.setattr(create_admin.settings, name, value)

    def _run() -> tuple[int, FakeAdminApi]:
        return create_admin.main(), api

    return _run


def test_main_creates_admin_and_reports_it(
    run_main: Callable[..., tuple[int, FakeAdminApi]], capsys: pytest.CaptureFixture[str]
) -> None:
    """Regresión (T-21): el mensaje final leía el perfil con la sesión ya cerrada y fallaba con
    DetachedInstanceError, aunque el administrador sí quedaba creado."""
    code, api = run_main()

    assert code == 0
    assert api.created == ["admin@example.com"]
    assert "Administrador creado: admin@example.com" in capsys.readouterr().out


def test_main_second_run_reports_existing_admin(
    run_main: Callable[..., tuple[int, FakeAdminApi]], capsys: pytest.CaptureFixture[str]
) -> None:
    run_main()

    code, api = run_main()

    assert code == 0
    assert api.created == ["admin@example.com"]  # la segunda vez no toca Auth
    assert "Ya existía el administrador admin@example.com" in capsys.readouterr().out


@pytest.mark.parametrize(
    "overrides", [{"role": UserRole.INSPECTOR}, {"role": UserRole.ADMIN, "is_active": False}]
)
def test_main_existing_profile_not_active_admin_fails_without_changes(
    run_main: Callable[..., tuple[int, FakeAdminApi]],
    make_profile: Callable[..., Profile],
    capsys: pytest.CaptureFixture[str],
    overrides: dict[str, object],
) -> None:
    """Si el correo ya es de un inspector o de un admin inactivo, no lo cambia y sale con 1."""
    make_profile(email="admin@example.com", **overrides)

    code, api = run_main()

    assert code == 1
    assert api.created == []
    assert "no es un administrador activo" in capsys.readouterr().err


def test_main_database_error_is_reported_without_traceback(
    run_main: Callable[..., tuple[int, FakeAdminApi]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from scripts import create_admin

    def _fail(*args: object, **kwargs: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("conexión cerrada"))

    monkeypatch.setattr(create_admin, "ensure_admin", _fail)

    code, _ = run_main()

    assert code == 1
    assert "Error de base de datos (OperationalError): conexión cerrada" in capsys.readouterr().err

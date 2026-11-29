"""RF-02-04 CA-2 y RN-02: fecha de la inspección y si cambia el sticker vigente (TESTING §2.5)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.services.ages import COLOMBIA_TZ
from app.services.inspection_rules import (
    EARTHQUAKE_AT,
    check_inspected_at,
    replaces_current_sticker,
)

NOW = datetime(2026, 11, 24, 14, 30, tzinfo=timezone.utc)
LAST = datetime(2026, 9, 1, 15, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# check_inspected_at — RF-02-04 CA-2
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "inspected_at",
    [
        EARTHQUAKE_AT,
        datetime(2026, 8, 10, 0, 0, tzinfo=COLOMBIA_TZ),
        datetime(2026, 8, 10, 5, 0, tzinfo=timezone.utc),
        LAST,
        NOW,
    ],
)
def test_check_inspected_at_from_earthquake_until_now_is_valid(inspected_at: datetime) -> None:
    assert check_inspected_at(inspected_at, NOW) == inspected_at


@pytest.mark.parametrize(
    "inspected_at",
    [
        EARTHQUAKE_AT - timedelta(seconds=1),
        datetime(2026, 8, 9, 23, 59, tzinfo=COLOMBIA_TZ),
        # 04:59 UTC del 10-ago es todavía 9-ago en Colombia
        datetime(2026, 8, 10, 4, 59, tzinfo=timezone.utc),
        datetime(2025, 12, 31, tzinfo=timezone.utc),
    ],
)
def test_check_inspected_at_before_earthquake_raises(inspected_at: datetime) -> None:
    with pytest.raises(ValueError, match="anterior al 10 de agosto de 2026"):
        check_inspected_at(inspected_at, NOW)


@pytest.mark.parametrize("inspected_at", [NOW + timedelta(seconds=1), NOW + timedelta(days=1)])
def test_check_inspected_at_future_raises(inspected_at: datetime) -> None:
    with pytest.raises(ValueError, match="futura"):
        check_inspected_at(inspected_at, NOW)


def test_check_inspected_at_compares_instants_not_wall_clock() -> None:
    """La misma hora en otra zona es el mismo instante: 09:30 en Colombia = 14:30 UTC = NOW."""
    same_instant = datetime(2026, 11, 24, 9, 30, tzinfo=COLOMBIA_TZ)

    assert check_inspected_at(same_instant, NOW) == same_instant


# ---------------------------------------------------------------------------
# replaces_current_sticker — RN-02
# ---------------------------------------------------------------------------


def test_replaces_current_sticker_first_inspection_is_current() -> None:
    """RF-02-05 CA-2: sin inspecciones previas, la primera pasa a ser la vigente."""
    assert replaces_current_sticker(LAST, None) is True


def test_replaces_current_sticker_newer_inspection_is_current() -> None:
    assert replaces_current_sticker(LAST + timedelta(days=1), LAST) is True


def test_replaces_current_sticker_same_date_is_current() -> None:
    """DATA-MODEL §4.1: `inspected_at >= last_inspection_at`; ante un empate gana la última
    registrada."""
    assert replaces_current_sticker(LAST, LAST) is True


def test_replaces_current_sticker_older_inspection_is_not_current() -> None:
    """RN-02: una inspección con fecha anterior a la última solo entra al historial."""
    assert replaces_current_sticker(LAST - timedelta(seconds=1), LAST) is False

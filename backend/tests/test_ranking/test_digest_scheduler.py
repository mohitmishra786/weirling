from __future__ import annotations

from datetime import datetime, time
from unittest.mock import MagicMock, patch

import pytest


def _make_user(tz: str = "UTC", preferred_hour: int = 7, preferred_minute: int = 0) -> MagicMock:
    user = MagicMock()
    user.timezone = tz
    user.digest_time_morning = time(preferred_hour, preferred_minute)
    return user


def test_is_digest_time_matches_when_in_window():
    """Should return True when current local time is within 15 minutes of preferred time."""
    import zoneinfo

    from app.workers.tasks.build_digest import _is_digest_time_for_user

    user = _make_user(tz="America/New_York", preferred_hour=8, preferred_minute=0)

    # Simulate 8:05 AM New York time
    ny_tz = zoneinfo.ZoneInfo("America/New_York")
    fake_now = datetime(2026, 1, 15, 8, 5, tzinfo=ny_tz)

    with patch("app.workers.tasks.build_digest.datetime") as mock_dt:
        mock_dt.now.return_value = fake_now
        result = _is_digest_time_for_user(user)

    assert result is True


def test_is_digest_time_misses_when_outside_window():
    """Should return False when current local time is more than 15 minutes from preferred time."""
    import zoneinfo

    from app.workers.tasks.build_digest import _is_digest_time_for_user

    user = _make_user(tz="America/New_York", preferred_hour=8, preferred_minute=0)

    # Simulate 6:00 AM New York time (2 hours before preferred)
    ny_tz = zoneinfo.ZoneInfo("America/New_York")
    fake_now = datetime(2026, 1, 15, 6, 0, tzinfo=ny_tz)

    with patch("app.workers.tasks.build_digest.datetime") as mock_dt:
        mock_dt.now.return_value = fake_now
        result = _is_digest_time_for_user(user)

    assert result is False


def test_is_digest_time_tolerates_invalid_timezone():
    """An unknown timezone string should fall back to UTC without crashing."""
    from app.workers.tasks.build_digest import _is_digest_time_for_user

    user = _make_user(tz="Invalid/Timezone", preferred_hour=0, preferred_minute=0)

    # Should not raise; just use UTC fallback
    try:
        result = _is_digest_time_for_user(user)
        assert isinstance(result, bool)
    except Exception as e:
        pytest.fail(f"_is_digest_time_for_user raised unexpectedly: {e}")


@pytest.mark.parametrize("name", ["Asia/Calcutta", "Asia/Kolkata"])
def test_digest_time_uses_old_and_new_timezone_names(name):
    """Browsers report Asia/Calcutta; 10:00 there is 04:30 UTC, not 10:00 UTC."""
    from datetime import UTC

    from app.workers.tasks.build_digest import _is_digest_time_for_user

    user = _make_user(tz=name, preferred_hour=10)
    assert _is_digest_time_for_user(user, now=datetime(2027, 1, 2, 4, 30, tzinfo=UTC))
    assert not _is_digest_time_for_user(user, now=datetime(2027, 1, 2, 10, 0, tzinfo=UTC))


def test_unknown_timezone_is_logged_not_silent():
    from app.utils import timezones

    timezones.zone_for.cache_clear()
    with patch.object(timezones.logger, "warning") as warning:
        assert timezones.zone_for("Invalid/Timezone").key == "UTC"
        assert timezones.zone_for(None).key == "UTC"
    warning.assert_called_once()

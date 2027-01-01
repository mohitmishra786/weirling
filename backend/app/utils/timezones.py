"""Look up a user's timezone (IANA name, as sent by their browser)."""

from __future__ import annotations

from functools import lru_cache
from zoneinfo import ZoneInfo

from app.utils.logging import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=1024)
def zone_for(name: str | None) -> ZoneInfo:
    """The named zone, or UTC with a warning when the name is unknown.

    Browsers still report pre-1993 names such as Asia/Calcutta. Debian leaves
    those out of its tzdata package, so they come from the PyPI one. Cached:
    each unknown name is logged once per process.
    """
    if not name:
        return ZoneInfo("UTC")
    try:
        return ZoneInfo(name)
    except Exception:
        logger.warning(f"Unknown timezone {name[:64]!r}; using UTC")
        return ZoneInfo("UTC")

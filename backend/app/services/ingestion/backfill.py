"""First fetch keeps the newest N items. Later digests cap items per source."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta


def _published(item) -> datetime | None:
    """Publication time in UTC; dates without a zone are taken as UTC."""
    moment = getattr(item, "published_at", None)
    return moment.replace(tzinfo=UTC) if moment and moment.tzinfo is None else moment


def newest_n(items: list, limit: int) -> list:
    if limit <= 0 or len(items) <= limit:
        return list(items)

    def stamp(item) -> datetime:
        return _published(item) or datetime.min.replace(tzinfo=UTC)

    ordered = sorted(items, key=stamp, reverse=True)
    return ordered[:limit]


# Entries older than this on a later poll are archive, not news.
ARCHIVE_DAYS = 30


def drop_archive(items: list, days: int = ARCHIVE_DAYS) -> list:
    """Without entries published more than `days` ago. The first fetch keeps the
    newest few; the next poll would otherwise store the rest of the archive as new."""
    cutoff = datetime.now(UTC) - timedelta(days=days)

    def recent(item) -> bool:
        published = _published(item)
        return published is None or published >= cutoff

    return [item for item in items if recent(item)]


def cap_per_source(items: list, cap: int) -> list:
    """Keep digest order, but no source contributes more than ``cap`` items."""
    if cap <= 0:
        return list(items)
    counts: dict[object, int] = {}
    kept = []
    for item in items:
        row = item[0] if isinstance(item, tuple) else item  # ranked rows are tuples
        key = getattr(row, "feed_id", None) or getattr(row, "source_id", None)
        used = counts.get(key, 0)
        if key is not None and used >= cap:
            continue
        counts[key] = used + 1
        kept.append(item)
    return kept

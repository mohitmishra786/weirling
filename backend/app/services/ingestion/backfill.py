"""First fetch keeps the newest N items. Later digests cap items per source."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta


def newest_n(items: list, limit: int) -> list:
    if limit <= 0 or len(items) <= limit:
        return list(items)

    def stamp(item) -> datetime:
        published = getattr(item, "published_at", None)
        return published or datetime.min

    ordered = sorted(items, key=stamp, reverse=True)
    return ordered[:limit]


# Entries older than this on a later poll are archive, not news.
ARCHIVE_DAYS = 30


def drop_archive(items: list, days: int = ARCHIVE_DAYS) -> list:
    """Without entries published more than `days` ago. The first fetch keeps the
    newest few; the next poll would otherwise store the rest of the archive as new."""
    cutoff = datetime.now(UTC) - timedelta(days=days)

    def recent(item) -> bool:
        published = getattr(item, "published_at", None)
        if published is None:
            return True
        return (published if published.tzinfo else published.replace(tzinfo=UTC)) >= cutoff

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

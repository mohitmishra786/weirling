"""Relative links, feed addresses given directly, and archives on later polls."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import feedparser
import pytest

from app.models.feed import Feed
from app.models.source import Source
from app.models.user import User
from app.services.ingestion.backfill import cap_per_source, drop_archive, newest_n
from app.services.ingestion.discover import discover_feed_candidates
from app.services.ingestion.feeds import sync_feeds
from app.services.ingestion.rss_parser import _items_from_feed

_FEED = """<?xml version="1.0"?><rss version="2.0"><channel><title>B</title>
<link>https://blog.example/</link><description>d</description>
<item><title>Post</title><link>/driver-hot-swap/</link><description>x</description></item>
<item><title>Full</title><link>https://other.example/p</link><description>x</description></item>
</channel></rss>"""


def test_relative_entry_links_resolve_against_the_site():
    items = _items_from_feed(feedparser.parse(_FEED), "https://blog.example/feed.xml")
    assert [i.url for i in items] == [
        "https://blog.example/driver-hot-swap/",
        "https://other.example/p",
    ]


def test_drop_archive_keeps_recent_and_undated_entries():
    now = datetime.now(UTC)
    new = SimpleNamespace(published_at=now - timedelta(days=2))
    old = SimpleNamespace(published_at=now - timedelta(days=400))
    naive = SimpleNamespace(published_at=(now - timedelta(days=1)).replace(tzinfo=None))
    undated = SimpleNamespace(published_at=None)
    assert drop_archive([new, old, naive, undated], 30) == [new, naive, undated]


def test_cap_applies_to_ranked_rows_in_order():
    row = lambda feed, n: (SimpleNamespace(feed_id=feed, source_id=None), n, {})  # noqa: E731
    rows = [row("a", 9), row("a", 8), row("b", 7), row("a", 6)]
    assert [r[1] for r in cap_per_source(rows, 2)] == [9, 8, 7]


@pytest.mark.asyncio
async def test_an_address_that_is_a_feed_is_its_own_candidate():
    found = await discover_feed_candidates("https://blog.example/atom", html=_FEED)
    assert [c.url for c in found] == ["https://blog.example/atom"]


@pytest.mark.asyncio
async def test_a_site_stored_as_a_page_becomes_a_feed_when_one_is_known(db_session):
    user = User(email="feed@example.com", hashed_password="x")
    db_session.add(user)
    await db_session.flush()
    url = "https://blog.example/feed.xml"
    page = Feed(key=url, url=url, feed_url=None, source_type="scraped", initial_backfill_done=True)
    source = Source(user_id=user.id, url=url, feed_url=url)
    db_session.add_all([page, source])
    await db_session.flush()

    await sync_feeds(db_session, user_id=user.id)

    assert source.feed_id == page.id
    assert (page.feed_url, page.source_type) == (url, "rss")
    assert page.initial_backfill_done is False


def test_a_malformed_link_costs_only_its_own_entry():
    broken = _FEED.replace("https://blog.example/<", "http://[<").replace(
        "/driver-hot-swap/", "http://["
    )
    items = _items_from_feed(feedparser.parse(broken), "https://blog.example/feed.xml")
    assert [i.url for i in items] == ["https://other.example/p"]


def test_newest_entries_can_mix_dated_and_undated():
    dated = SimpleNamespace(published_at=datetime.now(UTC))
    undated = SimpleNamespace(published_at=None)
    assert newest_n([undated, dated], 1) == [dated]

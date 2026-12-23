"""What a digest leaves out: off-topic, old and promotional items."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.models.content import ContentItem
from app.models.digest import DigestItem
from app.models.interest_graph import InterestNode
from app.models.source import Source
from app.models.user import User
from app.services.digest.builder import (
    CATCH_UP_LABEL,
    build_digest,
    calibrate_relevance,
    diversify_ranked,
    is_promotion,
)
from weirling_rank import Interest, UserRankingState, score_candidates


def _vec(cos: float, axis: int) -> list[float]:
    """A unit vector with the given cosine to axis 0."""
    v = np.zeros(384)
    v[0], v[axis] = cos, np.sqrt(1 - cos * cos)
    return v.tolist()


@pytest_asyncio.fixture
async def reader(db_session):
    user = User(
        email=f"r{uuid.uuid4().hex[:6]}@example.com", hashed_password="x", digest_max_items=6
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(
        InterestNode(
            user_id=user.id, topic_label="Compilers", topic_embedding=_vec(1.0, 1), weight=0.6
        )
    )
    return user


async def _add(session, user, title, cos, axis, *, source=None, published=None, fetched=None):
    now = datetime.now(UTC)
    if source is None:
        url = f"https://s{uuid.uuid4().hex[:8]}.example/feed"
        source = Source(user_id=user.id, url=url, feed_url=url)
        session.add(source)
        await session.flush()
    item = ContentItem(
        source_id=source.id,
        url=f"https://x.example/{uuid.uuid4().hex}",
        title=title,
        embedding=None if cos is None else _vec(cos, axis),
        published_at=now - (published or timedelta(hours=3)),
        fetched_at=now - (fetched or timedelta(hours=1)),
    )
    session.add(item)
    await session.flush()
    return source


async def _digest(session, user) -> dict[str, dict]:
    digest = await build_digest(user, session)
    rows = await session.execute(
        select(ContentItem.title, DigestItem.signal_breakdown)
        .join(DigestItem, DigestItem.content_item_id == ContentItem.id)
        .where(DigestItem.digest_id == digest.id)
    )
    return {row.title: row.signal_breakdown for row in rows}


@pytest.mark.asyncio
async def test_off_topic_old_and_promotional_items_stay_out(db_session, reader):
    good = {f"Compiler post {i}" for i in range(8)}
    for i, title in enumerate(sorted(good)):
        await _add(db_session, reader, title, 0.5, 10 + i)
    for i in range(30):
        await _add(db_session, reader, f"Startup news {i}", 0.1, 40 + i, published=timedelta(0))
    await _add(db_session, reader, "Old compiler post", 0.8, 4, published=timedelta(days=400))
    await _add(db_session, reader, "Compiler course: 40% off", 0.8, 5)
    placed = set(await _digest(db_session, reader))
    assert len(placed) == 6 and placed <= good


@pytest.mark.asyncio
async def test_feeds_that_match_nothing_still_give_a_digest(db_session, reader):
    for i in range(40):
        await _add(db_session, reader, f"Unrelated {i}", 0.1, 2 + i)
    assert len(await _digest(db_session, reader)) == 6


@pytest.mark.asyncio
async def test_a_removed_interest_no_longer_matches(db_session, reader):
    from app.services.ranking.ranker import load_state

    db_session.add(
        InterestNode(
            user_id=reader.id, topic_label="MLOps", topic_embedding=_vec(0.0, 9), weight=0.01
        )
    )
    await db_session.flush()
    labels = [n for i in (await load_state(reader, db_session)).interests for n in i.member_labels]
    assert labels == ["Compilers"]


def test_a_vague_title_from_an_on_topic_feed_beats_one_from_an_off_topic_feed():
    def row(feed, relevance):
        item = ContentItem(id=uuid.uuid4(), url="https://v.example", title="t", feed_id=feed)
        parts = {"semantic": 0.25 * relevance}
        return (item, 0.5, {"no_data": [], "semantic": relevance, "contributions": parts})

    storage, news = uuid.uuid4(), uuid.uuid4()
    vague, stray = row(storage, 0.25), row(news, 0.25)
    rows = [
        vague,
        stray,
        *(row(storage, 0.5) for _ in range(5)),
        *(row(news, 0.1) for _ in range(5)),
    ]
    kept, unknown = calibrate_relevance(rows)
    order = [r[0].id for r in kept]
    assert order.index(vague[0].id) < order.index(stray[0].id)
    assert unknown == []
    for _, prs, details in kept:  # the stored parts still explain the score
        assert 0.0 <= prs <= 1.0 and details["contributions"]["semantic"] >= 0.0


@pytest.mark.asyncio
async def test_a_feed_is_represented_by_its_best_items_not_its_newest(
    db_session, reader, monkeypatch
):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "digest_per_source_cap", 1)
    source = await _add(db_session, reader, "Newest", 0.4, 2, published=timedelta(hours=1))
    await _add(db_session, reader, "Best", 0.9, 3, source=source, published=timedelta(hours=5))
    assert set(await _digest(db_session, reader)) == {"Best"}


@pytest.mark.asyncio
async def test_unread_items_from_earlier_days_compete_with_new_ones(db_session, reader):
    await _add(db_session, reader, "Today", 0.7, 2)
    days = timedelta(days=5)
    await _add(db_session, reader, "Last week", 0.7, 3, published=days, fetched=days)
    placed = await _digest(db_session, reader)
    assert set(placed) == {"Today", "Last week"}
    assert placed["Last week"]["fallback_reason"] == CATCH_UP_LABEL
    assert "fallback_reason" not in placed["Today"]


@pytest.mark.asyncio
async def test_items_without_an_embedding_only_fill_a_short_digest(db_session, reader):
    for i in range(6):
        await _add(db_session, reader, f"Match {i}", 0.6, 2 + i)
    await _add(db_session, reader, "Not embedded", None, 0)
    assert "Not embedded" not in await _digest(db_session, reader)


def test_variety_does_not_outrank_relevance():
    def row(cos, axis, prs):
        item = ContentItem(id=uuid.uuid4(), url="https://d.example", title="t")
        item.embedding = _vec(cos, axis)
        return (item, prs, {})

    related = [row(0.7, 2 + i, 0.60 - i / 100) for i in range(4)]
    unrelated = row(0.0, 20, 0.50)
    assert diversify_ranked([*related, unrelated])[-1] is unrelated


def test_a_lone_topic_counts_as_much_as_one_in_a_group():
    def unit(*axes):
        v = np.zeros(8, dtype=np.float32)
        v[list(axes)] = 1.0
        return v / np.linalg.norm(v)

    group = np.stack([unit(0), unit(0, 1), unit(0, 2)])
    state = UserRankingState(
        user_id="u",
        weights={"semantic": 1.0}
        | {
            name: 0.0
            for name in (
                "reading_depth suggestion explicit_feedback source_trust content_quality "
                "temporal_context novelty"
            ).split()
        },
        interests=[
            Interest(group[0], 1.8, "Group", group, ["A", "B", "C"]),
            Interest(unit(5), 0.6, "Lone", unit(5)[None, :], ["Lone"]),
        ],
    )
    item = ContentItem(id=uuid.uuid4(), url="https://l.example", title="t")
    item.embedding = unit(5).tolist()
    scored = score_candidates(state, [item])[0]
    assert scored.features["semantic"] == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Holiday sale: 50% off yearly plans", True),
        ("Last chance to register", True),
        ("Cyber Monday outage postmortem", False),
        ("Cutting p99 latency by 50%", False),
    ],
)
def test_promotions_are_recognised_by_title(title, expected):
    assert is_promotion(ContentItem(title=title)) is expected


def test_one_busy_interest_leaves_room_for_the_others():
    from app.services.digest.sections import SectionBuilder

    def row(interest, prs):
        item = ContentItem(id=uuid.uuid4(), url="https://i.example", title="t")
        return (item, prs, {"_interest": interest})

    rows = [row("World models", 0.9 - i / 100) for i in range(20)]
    rows += [row(name, 0.5) for name in ("Linux", "Storage engines", "Compilers") for _ in range(4)]
    sections = SectionBuilder(total_items=12).build(rows)
    placed = [details["_interest"] for sec in sections.values() for _, _, details in sec.items]
    assert len(placed) >= 10
    assert placed.count("World models") == 4
    assert {"World models", "Linux", "Storage engines"} <= set(placed)

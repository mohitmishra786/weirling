"""Articles, videos and papers: the feed filter and the two-paper email limit."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select

from app.models.content import ContentItem
from app.models.digest import Digest, DigestItem
from app.models.source import Source
from app.models.user import User
from app.services.content_kind import KINDS, kind_filter, kind_of

EXAMPLES = {
    "https://www.youtube.com/watch?v=abc": "video",
    "https://youtu.be/abc": "video",
    "https://vimeo.com/123": "video",
    "https://arxiv.org/abs/2612.01234": "paper",
    "https://www.biorxiv.org/content/10.1101/2026.01.01v1": "paper",
    "https://pnas.org/doi/abs/10.1073/pnas.2617315123?af=R": "paper",
    "https://science.org/doi/abs/10.1126/science.aec8672?af=R": "paper",
    "https://www.science.org/content/article/some-news": "article",
    "https://cell.com/cell/fulltext/S0092-8674(26)00995-5?rss=yes": "paper",
    "https://nature.com/articles/s41586-026-04072-1": "paper",
    "https://nature.com/articles/d41586-026-04072-1": "article",
    "https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0364852": "paper",
    "https://dl.acm.org/doi/10.1145/1": "paper",
    "https://clickhouse.com/blog/post": "article",
    "https://notarxiv.org/abs/1": "article",
    "https://blog.example/why-arxiv.org/abs/matters": "article",
}


def test_kind_of():
    assert {url: kind_of(url) for url in EXAMPLES} == EXAMPLES
    assert kind_of(None) == "article"


@pytest.mark.asyncio
async def test_postgres_agrees_with_python(db_session):
    for url in EXAMPLES:
        db_session.add(ContentItem(url=url, title=url, fetched_at=datetime.now(UTC)))
    await db_session.flush()
    for kind in KINDS:
        rows = (
            (await db_session.execute(select(ContentItem.url).where(kind_filter(kind))))
            .scalars()
            .all()
        )
        assert set(rows) == {url for url, k in EXAMPLES.items() if k == kind}


async def _reader(client, db_session):
    email = f"{uuid.uuid4().hex[:10]}@example.com"
    resp = await client.post(
        "/api/v1/auth/register", json={"email": email, "password": "Str0ng-pass-word!"}
    )
    assert resp.status_code == 201, resp.text
    user = (await db_session.execute(select(User).where(User.email == email))).scalar_one()
    source = Source(user_id=user.id, url="https://mixed.example/feed")
    db_session.add(source)
    await db_session.flush()
    return user, source, {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _item(source, url: str, title: str) -> ContentItem:
    return ContentItem(source_id=source.id, url=url, title=title, fetched_at=datetime.now(UTC))


@pytest.mark.asyncio
async def test_feed_filters_by_kind(client, db_session):
    _, source, headers = await _reader(client, db_session)
    db_session.add_all(
        [
            _item(source, "https://arxiv.org/abs/1", "A paper"),
            _item(source, "https://youtu.be/1", "A video"),
            _item(source, "https://mixed.example/1", "A post"),
        ]
    )
    await db_session.commit()

    async def titles(query: str = "") -> list[tuple[str, str]]:
        resp = await client.get(f"/api/v1/content/feed{query}", headers=headers)
        assert resp.status_code == 200, resp.text
        return sorted((r["content"]["title"], r["content"]["kind"]) for r in resp.json())

    assert await titles() == [("A paper", "paper"), ("A post", "article"), ("A video", "video")]
    assert await titles("?kind=paper") == [("A paper", "paper")]
    assert await titles("?kind=video") == [("A video", "video")]
    assert await titles("?kind=article") == [("A post", "article")]
    assert (
        await client.get("/api/v1/content/feed?kind=podcast", headers=headers)
    ).status_code == 422


async def _sent_email(user, source, urls: list[str], db_session) -> dict:
    from app.services.digest.delivery import deliver_digest

    items = [_item(source, url, f"Title {n}") for n, url in enumerate(urls)]
    db_session.add_all(items)
    digest = Digest(
        user_id=user.id,
        generated_at=datetime.now(UTC),
        delivery_method="email",
        section_counts={"lead": len(items)},
        total_items=len(items),
    )
    db_session.add(digest)
    await db_session.flush()
    for n, item in enumerate(items):
        db_session.add(
            DigestItem(
                digest_id=digest.id,
                content_item_id=item.id,
                position=n,
                section="lead",
                prs_score=0.5,
                signal_breakdown={},
            )
        )
    await db_session.flush()
    with (
        patch("app.services.digest.delivery.send_email", AsyncMock(return_value=True)) as send,
        patch("app.services.email_verification.may_email", return_value=True),
    ):
        assert await deliver_digest(digest, user, db_session)
    return send.call_args.kwargs


@pytest.mark.asyncio
async def test_email_has_two_papers_and_links_to_the_rest(client, db_session):
    user, source, _ = await _reader(client, db_session)
    urls = [f"https://arxiv.org/abs/{n}" for n in range(4)] + ["https://mixed.example/a"]
    sent = await _sent_email(user, source, urls, db_session)
    for body in (sent["html_body"], sent["text_body"]):
        assert [n for n in range(5) if f"Title {n}" in body] == [0, 1, 4]
        assert "2 more papers are in your digest" in body
        assert "/digest?id=" in body
    assert "3 items ranked for you" in sent["html_body"]


@pytest.mark.asyncio
async def test_a_papers_only_digest_is_emailed_whole(client, db_session):
    user, source, _ = await _reader(client, db_session)
    urls = [f"https://arxiv.org/abs/{n}" for n in range(4)]
    sent = await _sent_email(user, source, urls, db_session)
    assert all(f"Title {n}" in sent["html_body"] for n in range(4))
    assert "in your digest</a>" not in sent["html_body"]

"""The Creators page lists the people behind followed feeds."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.models.blocked_url import BlockedUrl
from app.models.content import ContentItem
from app.models.creator import Creator, CreatorPlatform
from app.models.source import Source
from app.models.user import User
from app.services.creator.following import creator_name, person_name
from app.services.creator.resolver import _same_show, podcast_show_name

YT = "https://www.youtube.com/feeds/videos.xml?channel_id=UC1"


def test_who_a_feed_belongs_to():
    blog = "https://example.com/feed.xml"
    assert creator_name("CppCon", YT, {}, 0) == "CppCon"
    assert creator_name("matklad", blog, {"Alex Kladov": 9}, 9) == "Alex Kladov"
    assert creator_name("Metadata (Murat Demirbas)", blog, {"Murat": 22}, 22) == "Murat Demirbas"
    assert creator_name("Matt Godbolt's blog", blog, {}, 14) == "Matt Godbolt"
    assert creator_name("Marc Brooker", blog, {"m@x.com (Marc Brooker)": 5}, 5) == "Marc Brooker"
    # Companies, teams and sites with many writers are not one creator.
    assert creator_name("Cloudflare Blog", blog, {"A B": 2, "C D": 1}, 20) is None
    assert creator_name("Netflix Tech Blog", blog, {"Netflix Technology Blog": 9}, 9) is None
    assert (
        creator_name("Systems Approach", blog, {"Larry Peterson": 4, "Bruce Davie": 4}, 8) is None
    )
    assert creator_name("Trail of Bits", blog, {}, 18) is None
    # A podcast is one creator wherever its feed is hosted.
    assert creator_name("Oxide and Friends Podcast", blog, {}, 9) == "Oxide and Friends Podcast"
    assert person_name("linkers and ELF") is None


def test_podcast_names():
    assert podcast_show_name("Oxide and Friends | Podcast on Spotify") == "Oxide and Friends"
    assert _same_show("The Podcast", "the podcast")
    assert _same_show("Oxide and Friends", "Oxide And Friends")
    assert not _same_show("Signals and Threads", "Threads of Life")


@pytest.mark.asyncio
async def test_following_groups_one_person_and_hides_other_readers_items(
    client: AsyncClient, db_session, test_user_data
):
    registered = await client.post("/api/v1/auth/register", json=test_user_data)
    assert registered.status_code in (200, 201)
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": test_user_data["email"], "password": test_user_data["password"]},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    user = (
        await db_session.execute(select(User).where(User.email == test_user_data["email"]))
    ).scalar_one()
    other = User(email=f"o{uuid.uuid4().hex[:6]}@example.com", hashed_password="x")
    db_session.add(other)
    await db_session.flush()

    tag = uuid.uuid4().hex[:8]
    channel = Source(user_id=user.id, url=YT, feed_url=YT, name="Matt Godbolt")
    blog = Source(
        user_id=user.id,
        url=f"https://{tag}.example/",
        feed_url=f"https://{tag}.example/feed.atom",
        name="Matt Godbolt's blog",
    )
    company = Source(user_id=user.id, url="https://acme.example/", name="Acme Engineering")
    added = Creator(user_id=user.id, display_name="Ada Lovelace")
    db_session.add_all([channel, blog, company, added])
    await db_session.flush()
    platform = CreatorPlatform(
        creator_id=added.id, platform="blog", platform_url=f"https://ada-{tag}.example/"
    )
    db_session.add(platform)
    await db_session.flush()
    now = datetime.now(UTC)
    # Taken down: must not appear even though it is the newest.
    db_session.add_all(
        [
            BlockedUrl(url_key=f"https://{tag}.example/gone", reason="test"),
            ContentItem(
                source_id=blog.id,
                url=f"https://{tag}.example/gone",
                title="Taken down",
                published_at=now + timedelta(minutes=1),
                fetched_at=now,
            ),
        ]
    )
    for n in range(4):
        db_session.add(
            ContentItem(
                source_id=channel.id,
                url=f"https://{tag}.example/v{n}",
                title=f"Video {n}",
                published_at=now - timedelta(days=n + 1),
                fetched_at=now,
            )
        )
    db_session.add_all(
        [
            ContentItem(
                source_id=blog.id,
                url=f"https://{tag}.example/post",
                title="Newest post",
                published_at=now,
                fetched_at=now,
            ),
            ContentItem(
                source_id=blog.id,
                owner_user_id=other.id,
                url=f"https://{tag}.example/private",
                title="Someone else's private item",
                published_at=now,
                fetched_at=now,
            ),
            ContentItem(
                creator_platform_id=platform.id,
                url=f"https://{tag}.example/ada",
                title="Ada's post",
                published_at=now,
                fetched_at=now,
            ),
        ]
    )
    await db_session.commit()

    body = (await client.get("/api/v1/creators/following", headers=headers)).json()
    assert [c["name"] for c in body] == ["Ada Lovelace", "Matt Godbolt"]
    ada, matt = body
    assert ada["creator_id"] == str(added.id)
    assert [p["title"] for p in ada["latest"]] == ["Ada's post"]
    assert matt["creator_id"] is None
    assert {p["platform"] for p in matt["platforms"]} == {"youtube", "blog"}
    assert [p["title"] for p in matt["latest"]] == ["Newest post", "Video 0", "Video 1"]


@pytest.mark.asyncio
async def test_following_needs_a_session(client: AsyncClient):
    assert (await client.get("/api/v1/creators/following")).status_code == 401


@pytest.mark.asyncio
async def test_refresh_script_rewrites_old_summaries(db_session):
    from scripts.refresh_summaries import refresh

    item = ContentItem(
        url=f"https://{uuid.uuid4().hex}.example/x",
        title="A title",
        full_text="https://example.com\n---\nThe allocator keeps freed blocks in per-thread lists.",
        summary_brief="https://example.com --- The allocator",
        summary_detailed="https://example.com --- The allocator",
        summary_source="extractive",
        fetched_at=datetime.now(UTC),
    )
    db_session.add(item)
    await db_session.commit()
    item_id = item.id
    await refresh(db_session)
    fresh = await db_session.get(ContentItem, item_id)
    assert fresh.summary_brief == "The allocator keeps freed blocks in per-thread lists."

"""People and channels a reader already follows, found from their sources.

The Creators page used to list only creators added there by hand, so it was
empty for someone who imported feeds. A followed feed counts as a creator when
it belongs to one: a YouTube channel, a personal page on a publishing
platform, or a site where one named person writes nearly everything. Company
blogs and news sites are left on the Sources page.
"""

from __future__ import annotations

import re
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import ContentItem
from app.models.creator import Creator
from app.models.feed import Feed
from app.models.source import Source
from app.services.creator.resolver import PLATFORM_CAPABILITIES, _detect_platform
from app.services.feed_identity import visible_item_filter
from app.services.takedown import not_blocked_filter

# Platforms where an account is a person or a channel, whatever it is called.
_PERSONAL_PLATFORMS = {"youtube", "bluesky", "mastodon", "podcast", "twitter"}
_LATEST = 3
# One name on this share of a feed's articles makes it that person's feed.
_AUTHOR_SHARE = 0.75
_ORG_WORD = re.compile(
    r"\b(?:ai|app|blog|company|database|developers?|docs|engineering|foundation|group|inc|"
    r"institute|journal|labs?|magazine|media|network|news|newsletter|official|papers|planet|"
    r"podcast|press|project|research|review|science|software|systems?|team|tech|technology|"
    r"times|university|weekly|zero)\b",
    re.I,
)
_NAME = re.compile(r"^[^\W\d_][\w.'’-]*(?: [^\W\d_][\w.'’-]*){1,3}$")


@dataclass
class FollowedPlatform:
    platform: str
    display_label: str
    url: str
    source_id: uuid.UUID | None = None


@dataclass
class FollowedCreator:
    name: str
    platforms: list[FollowedPlatform]
    creator_id: uuid.UUID | None = None
    latest: list[dict] = field(default_factory=list)

    @property
    def last_published_at(self) -> datetime | None:
        return max((i["published_at"] for i in self.latest if i["published_at"]), default=None)


def _feed_platform(name: str, url: str) -> str:
    """The platform, reading "podcast" from the name: shows are hosted anywhere."""
    platform = _detect_platform(url)
    if platform == "blog" and re.search(r"\bpodcast\b", name, re.I):
        return "podcast"
    return platform


def person_name(text: str | None) -> str | None:
    """`text` when it reads as a person's name, else None."""
    if not text:
        return None
    # "ada@example.com (Ada Lovelace)" is how RSS writes an author.
    match = re.match(r"^\S+@\S+\s*\((.+)\)$", text.strip())
    name = " ".join((match.group(1) if match else text).split())
    if not _NAME.match(name) or _ORG_WORD.search(name):
        return None
    if any(
        not word[0].isupper() for word in name.split() if word[0].islower() != word[0].isupper()
    ):
        return None
    return name


def creator_name(
    source_name: str | None, url: str, authors: dict[str, int], total: int
) -> str | None:
    """Who a followed feed belongs to, or None when it is not one creator's."""
    name = (source_name or "").strip()
    if _feed_platform(name, url) in _PERSONAL_PLATFORMS:
        return name or None
    # "Metadata (Murat Demirbas)" and "Ada Lovelace's blog" say it themselves.
    in_brackets = re.search(r"\(([^)]+)\)\s*$", name)
    if in_brackets and (found := person_name(in_brackets.group(1))):
        return found
    if authors:
        author, count = max(authors.items(), key=lambda pair: pair[1])
        if count / max(1, total) >= _AUTHOR_SHARE and (found := person_name(author)):
            return found
        if len(authors) > 1:
            return None
    bare = re.sub(r"\s*\([^)]*\)\s*$", "", name)
    bare = re.sub(r"['’]s? (?:blog|newsletter|site|notes)$", "", bare, flags=re.I)
    return person_name(bare)


def _platform_of(source: Source) -> FollowedPlatform:
    address = source.feed_url or source.url
    kind = _feed_platform(source.name or "", address)
    label = PLATFORM_CAPABILITIES.get(kind, {}).get("display_label", "Blog / Site")
    if source.source_type == "newsletter":
        kind, label = "newsletter", "Newsletter"
    channel = re.search(r"[?&]channel_id=([\w-]+)", address)
    if kind == "youtube" and channel:
        page = f"https://www.youtube.com/channel/{channel.group(1)}"
    elif source.url != source.feed_url:
        page = source.url
    else:  # Only the feed's address is known: link the site, not the XML.
        parsed = urlparse(address)
        page = f"{parsed.scheme}://{parsed.netloc}/"
    return FollowedPlatform(kind, label, page, source.id)


async def followed_creators(session: AsyncSession, user_id: uuid.UUID) -> list[FollowedCreator]:
    """Added creators first, then the ones found in sources; newest post first."""
    creators = list(
        (await session.execute(select(Creator).where(Creator.user_id == user_id))).scalars().all()
    )
    for creator in creators:
        await session.refresh(creator, ["platforms"])
    sources = list(
        (
            await session.execute(
                select(Source).where(Source.user_id == user_id, Source.is_active.is_(True))
            )
        )
        .scalars()
        .all()
    )

    # A creator's posts may have been stored through a followed source, or by
    # another reader's subscription to the same feed: match by feed as well.
    creator_feed_urls = {p.feed_url for c in creators for p in c.platforms if p.feed_url}
    feed_of_url: dict[str, uuid.UUID] = {}
    if creator_feed_urls:
        rows = await session.execute(
            select(Feed.key, Feed.id).where(Feed.key.in_(creator_feed_urls))
        )
        feed_of_url = dict(rows.tuples().all())

    feed_ids = {s.feed_id for s in sources if s.feed_id} | set(feed_of_url.values())
    source_ids = {s.id for s in sources}
    platform_ids = {p.id for c in creators for p in c.platforms}
    in_scope = (
        or_(
            ContentItem.feed_id.in_(feed_ids),
            ContentItem.source_id.in_(source_ids),
            ContentItem.creator_platform_id.in_(platform_ids),
        ),
        visible_item_filter(user_id),
        not_blocked_filter(),
    )

    # Every item is counted under each id it carries, so one lookup by feed,
    # source or platform finds it.
    authors: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    totals: dict[uuid.UUID, int] = defaultdict(int)
    grouped = await session.execute(
        select(ContentItem.feed_id, ContentItem.source_id, ContentItem.author, func.count())
        .where(*in_scope)
        .group_by(ContentItem.feed_id, ContentItem.source_id, ContentItem.author)
    )
    for feed_id, source_id, author, count in grouped.all():
        key = feed_id or source_id
        if key is None:
            continue
        totals[key] += count
        if author:
            authors[key][author] += count

    when = func.coalesce(ContentItem.published_at, ContentItem.fetched_at)
    bucket = func.coalesce(
        ContentItem.feed_id, ContentItem.source_id, ContentItem.creator_platform_id
    )
    ranked = (
        select(
            ContentItem.id,
            ContentItem.title,
            ContentItem.published_at,
            ContentItem.feed_id,
            ContentItem.source_id,
            ContentItem.creator_platform_id,
            when.label("at"),
            func.row_number().over(partition_by=bucket, order_by=when.desc()).label("place"),
        )
        .where(*in_scope)
        .subquery()
    )
    latest: dict[uuid.UUID, dict[uuid.UUID, dict]] = defaultdict(dict)
    for row in await session.execute(select(ranked).where(ranked.c.place <= _LATEST)):
        item = {"id": row.id, "title": row.title, "published_at": row.published_at or row.at}
        for key in (row.feed_id, row.source_id, row.creator_platform_id):
            if key is not None:
                latest[key][row.id] = item

    def newest(keys: list[uuid.UUID | None]) -> list[dict]:
        merged = {i: item for key in keys if key for i, item in latest.get(key, {}).items()}
        return sorted(merged.values(), key=lambda i: i["published_at"], reverse=True)[:_LATEST]

    out: list[FollowedCreator] = []
    for creator in creators:
        keys: list[uuid.UUID | None] = [p.id for p in creator.platforms]
        keys += [feed_of_url.get(p.feed_url) for p in creator.platforms if p.feed_url]
        out.append(
            FollowedCreator(
                name=creator.display_name,
                creator_id=creator.id,
                platforms=[
                    FollowedPlatform(
                        p.platform,
                        PLATFORM_CAPABILITIES.get(p.platform, {}).get(
                            "display_label", p.platform.title()
                        ),
                        p.platform_url,
                    )
                    for p in creator.platforms
                ],
                latest=newest(keys),
            )
        )

    # The same person's blog and channel are one creator.
    people: dict[str, tuple[FollowedCreator, list[uuid.UUID | None]]] = {}
    for source in sources:
        address = source.feed_url or source.url
        if address in creator_feed_urls:
            continue
        key = source.feed_id or source.id
        name = creator_name(source.name, address, authors.get(key, {}), totals.get(key, 0))
        if name is None:
            continue
        platform = _platform_of(source)
        # Two channels on one platform with the same name are two people.
        who = name.casefold()
        while who in people and any(
            p.platform == platform.platform for p in people[who][0].platforms
        ):
            who += "+"
        entry, keys = people.setdefault(who, (FollowedCreator(name, []), []))
        entry.platforms.append(platform)
        keys += [source.feed_id, source.id]
    for entry, keys in people.values():
        entry.latest = newest(keys)
        out.append(entry)

    def order(creator: FollowedCreator) -> tuple[bool, float, str]:
        last = creator.last_published_at
        return (creator.creator_id is None, -(last.timestamp() if last else 0), creator.name)

    return sorted(out, key=order)

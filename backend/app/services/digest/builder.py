from __future__ import annotations

import asyncio
import hashlib
import math
import re
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select, true
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.content import ContentItem, UserContentInteraction
from app.models.digest import Digest, DigestFeedbackPrompt, DigestImpression, DigestItem
from app.models.source import Source
from app.models.user import User
from app.services.digest.sections import SectionBuilder, _minutes
from app.services.ingestion.observe import timed_stage
from app.services.ranking.engine import rank_content_for_user
from app.utils.logging import get_logger

logger = get_logger(__name__)

NEW_USER_THRESHOLD_DAYS = 14  # Use collaborative warmup for users younger than this

# Serendipity ("discovery") candidates should be interest-*adjacent* — near the
# edges of the user's interest clusters — not merely recent items from strangers'
# sources (audit 04-1). In pgvector cosine-distance terms (1 - cosine_similarity),
# we take items whose distance to the user's closest interest falls in a band that
# is related but outside the already-core region.
SERENDIPITY_MIN_DISTANCE = 0.35  # closer than this ≈ already core interest
SERENDIPITY_MAX_DISTANCE = 0.75  # farther than this ≈ unrelated noise
# Strongest interests discovery looks around (one distance each in the query).
DISCOVERY_INTERESTS = 30


async def _select_serendipity_candidates(
    user: User,
    source_ids: list,
    cutoff: datetime,
    count: int,
    session: AsyncSession,
    *,
    feed_ids: list | None = None,
) -> list[ContentItem]:
    """Pick discovery candidates adjacent to the user's interests.

    Compares each item with every interest separately and keeps the closest
    match. The average of several interests lies between them, near none, and
    picked items related to nothing the reader follows. Falls back to recent
    public content for a user with no interests yet (brand-new users).
    """
    from app.models.interest_graph import InterestNode
    from app.services.takedown import not_blocked_filter

    base_filters = [
        ContentItem.fetched_at >= cutoff,
        ContentItem.owner_user_id.is_(None),  # never surface others' private content
        not_blocked_filter(),
        # A feed its last reader dropped is no recommendation.
        or_(
            ContentItem.origin == "discovery",
            ContentItem.feed_id.is_(None),
            ContentItem.feed_id.in_(
                select(Source.feed_id).where(
                    Source.feed_id.isnot(None),
                    Source.is_active.is_(True),
                )
            ),
        ),
        _recent_enough(),
    ]
    if source_ids or feed_ids:
        from app.services.feed_identity import outside_user_feeds

        base_filters.append(outside_user_feeds(source_ids, feed_ids or []))

    from app.services.embeddings.registry import MINILM, active_spec

    active = active_spec(
        model=get_settings().embedding_model,
        cutover=get_settings().embedding_cutover_enabled,
    )
    from app.services.embeddings.registry import same_model
    from app.services.ranking.ranker import REMOVED_WEIGHT

    now = datetime.now(UTC)
    nodes = await session.execute(
        select(InterestNode)
        .where(
            InterestNode.user_id == user.id,
            InterestNode.weight > REMOVED_WEIGHT,
            InterestNode.topic_embedding.isnot(None),
            or_(InterestNode.suppressed_until.is_(None), InterestNode.suppressed_until <= now),
        )
        .order_by(InterestNode.weight.desc())
        .limit(DISCOVERY_INTERESTS)
    )
    vectors = [
        node.topic_embedding
        for node in nodes.scalars()
        if same_model(node.embedding_model, None, active)
    ]
    if vectors:
        distance = func.least(*(ContentItem.embedding.cosine_distance(v) for v in vectors))
        model_cond = (
            or_(
                ContentItem.embedding_model == active.name,
                ContentItem.embedding_model == active.name.split("/")[-1],
            )
            if active.name != MINILM
            else or_(
                ContentItem.embedding_model == active.name,
                ContentItem.embedding_model == active.name.split("/")[-1],
                ContentItem.embedding_model.is_(None),
            )
        )
        # The feed's average counts as much as the item: one word in common
        # ("school vulnerability") is weak evidence from a feed about other things.
        feed = func.coalesce(ContentItem.feed_id, ContentItem.source_id, ContentItem.id)
        near = (
            select(
                ContentItem.id,
                distance.label("distance"),
                func.avg(distance).over(partition_by=feed).label("feed_distance"),
            )
            .where(*base_filters, ContentItem.embedding.isnot(None), model_cond)
            .subquery()
        )
        result = await session.execute(
            select(ContentItem)
            .join(near, near.c.id == ContentItem.id)
            .where(near.c.distance.between(SERENDIPITY_MIN_DISTANCE, SERENDIPITY_MAX_DISTANCE))
            .order_by((near.c.distance + near.c.feed_distance).asc(), ContentItem.id)
            .limit(count)
        )
        candidates = [item for item in result.scalars().all() if not is_promotion(item)]
        if candidates:
            return candidates
        # No adjacent items in-window — fall through to the recency fallback.

    result = await session.execute(
        select(ContentItem)
        .where(*base_filters)
        .order_by(ContentItem.fetched_at.desc())
        .limit(count)
    )
    return [item for item in result.scalars().all() if not is_promotion(item)]


# Quiet day (#142): when the user's feeds produced nothing new in the window,
# catch up on unread items from their own feeds instead of an empty digest.
QUIET_FALLBACK_WINDOW = timedelta(days=14)
QUIET_FALLBACK_LABEL = "Your sources were quiet: catching up from the last two weeks"
CATCH_UP_LABEL = "Unread from the last two weeks"
# Newest items per feed that compete; DIGEST_PER_SOURCE_CAP limits how many are placed.
CANDIDATES_PER_FEED = 10

# Sales and event reminders some feeds mix in with their articles.
_PROMOTION = re.compile(
    r"\b\d{1,2}% (?:off|discount)\b"
    r"|\b(?:black friday|cyber monday|holiday|flash|year[- ]end) (?:sale|deal|offer|discount)s?\b"
    r"|\bearly[- ]bird (?:pricing|price|ticket|discount|offer)s?\b"
    r"|\blast chance to (?:register|enroll|enrol|join|save|buy|sign up)\b"
    r"|\b(?:sale|offer|discount|enrollment) (?:ends|closes)\b"
    r"|\b(?:promo|coupon|discount) code\b",
    re.IGNORECASE,
)


def is_promotion(item: ContentItem) -> bool:
    return bool(_PROMOTION.search(item.title or ""))


def _dated():
    """When an item came out; feeds without dates fall back to when we saw it."""
    return func.coalesce(ContentItem.published_at, ContentItem.fetched_at)


def _recent_enough():
    """Published lately, even if only just fetched: a new feed brings its archive."""
    return _dated() >= datetime.now(UTC) - QUIET_FALLBACK_WINDOW


def calibrate_relevance(ranked: list[tuple]) -> tuple[list[tuple], list[tuple]]:
    """Judge every item against the reader's own pool, not a fixed similarity.

    Returns (rows that stand out as relevant, rows with no embedding to judge by),
    both best first. Rows are unchanged for a reader without interests.

    Raw cosines between a short topic name and an article sit in a narrow band
    that depends on the topic and the feed mix, so an absolute cutoff is wrong
    for most readers, and freshness outweighed the match. Instead:

    - an item's relevance averages its own match with its feed's usual match (a
      storage engineer's vaguely titled post is still likely to be on topic);
    - relevance is stretched over the pool before it enters the score;
    - in a pool large enough to show two groups, the weaker one is left out.
    """
    known: list[tuple] = []
    unknown: list[tuple] = []
    for row in ranked:
        judged = "semantic" in row[2] and "semantic" not in row[2].get("no_data", ())
        (known if judged else unknown).append(row)
    if not known:
        return ranked, []
    own = [float(row[2]["semantic"]) for row in known]
    mean = sum(own) / len(own)
    totals: dict = {}
    for row, value in zip(known, own, strict=True):
        if row[2].get("_serendipity_candidate"):
            continue  # picked for being close, so they say nothing about their feed
        total, count = totals.get(_feed_of(row[0]), (0.0, 0))
        totals[_feed_of(row[0])] = (total + value, count + 1)
    combined = []
    for row, value in zip(known, own, strict=True):
        if row[2].get("_serendipity_candidate"):
            combined.append((value + mean) / 2)
            continue
        total, count = totals[_feed_of(row[0])]
        # The feed's other items, pulled to the pool mean when there are few.
        feed = (total - value + FEED_PRIOR * mean) / (count - 1 + FEED_PRIOR)
        combined.append((value + feed) / 2)
    low, spread = min(combined), max(combined) - min(combined)
    cutoff = _two_group_cutoff(combined) if len(combined) >= MIN_POOL_TO_SPLIT else low

    # The same for every row; read off one that has a match to divide by.
    weight = next(
        (r[2]["contributions"]["semantic"] / r[2]["semantic"] for r in known if r[2]["semantic"]),
        0.0,
    )
    kept = []
    for (item, prs, breakdown), value in zip(known, combined, strict=True):
        if value < cutoff:
            continue
        parts = dict(breakdown["contributions"])
        before = parts["semantic"]
        if spread > 1e-9:
            scaled = (value - low) / spread
            parts["semantic"] = weight * scaled
            prs = min(1.0, max(0.0, prs + parts["semantic"] - before))
            breakdown = {**breakdown, "semantic": round(scaled, 6), "contributions": parts}
        kept.append((item, prs, breakdown))
    kept.sort(key=lambda row: row[1], reverse=True)
    return kept, unknown


# How many average items a feed's own record is weighed against.
FEED_PRIOR = 3
# Below this, a pool is too small to tell a relevant group from the rest.
MIN_POOL_TO_SPLIT = 30


def _feed_of(item: ContentItem):
    return item.feed_id or item.source_id or item.id


def _two_group_cutoff(values: list[float]) -> float:
    """Otsu's method: the split that best separates the values into two groups."""
    ordered = sorted(values)
    total, left, best, cutoff = sum(ordered), 0.0, -1.0, ordered[0]
    for i in range(1, len(ordered)):
        left += ordered[i - 1]
        gap = left / i - (total - left) / (len(ordered) - i)
        between = i * (len(ordered) - i) * gap * gap
        if between > best:
            best, cutoff = between, ordered[i]
    return cutoff


async def _has_interests(user: User, session: AsyncSession) -> bool:
    from app.models.interest_graph import InterestNode
    from app.services.ranking.ranker import REMOVED_WEIGHT

    found = await session.execute(
        select(InterestNode.id)
        .where(
            InterestNode.user_id == user.id,
            InterestNode.weight > REMOVED_WEIGHT,
            InterestNode.topic_embedding.isnot(None),
        )
        .limit(1)
    )
    return found.first() is not None


async def _quiet_day_fallback(
    user: User, source_ids: list, feed_ids: list, session: AsyncSession
) -> list[ContentItem]:
    """Unread, never-digested items from the user's own feeds, newest first."""
    from app.services.feed_identity import from_user_feeds, visible_item_filter

    already_digested = (
        select(DigestItem.content_item_id)
        .join(Digest, Digest.id == DigestItem.digest_id)
        .where(Digest.user_id == user.id)
    )
    from app.services.takedown import not_blocked_filter

    opened = select(UserContentInteraction.content_item_id).where(
        UserContentInteraction.user_id == user.id,
        UserContentInteraction.opened_at.isnot(None),
    )
    result = await session.execute(
        select(ContentItem)
        .where(
            from_user_feeds(source_ids, feed_ids),
            ContentItem.fetched_at >= datetime.now(UTC) - QUIET_FALLBACK_WINDOW,
            visible_item_filter(user.id),
            not_blocked_filter(),
            ContentItem.id.notin_(already_digested),
            ContentItem.id.notin_(opened),
            _recent_enough(),
        )
        .order_by(_dated().desc(), ContentItem.id)
        .limit(get_settings().digest_candidate_limit)
    )
    return [item for item in result.scalars().all() if item.rankable and not is_promotion(item)]


async def _candidates(
    user: User, source_ids: list, feed_ids: list, cutoff: datetime, session: AsyncSession
) -> list[ContentItem]:
    """The items a digest build ranks (#313): the newest rankable items in the
    window, at most CANDIDATES_PER_FEED per feed, up to
    DIGEST_CANDIDATE_LIMIT, newest first by publication date. Fetch time ties for
    every item of a new feed, so ordering by it picked from the archive at random. Without an ORDER BY the old LIMIT 200 handed the ranker an
    arbitrary subset, and every feed past it never competed."""
    from app.services.feed_identity import from_user_feeds, visible_item_filter
    from app.services.takedown import not_blocked_filter

    settings_ = get_settings()
    cap = CANDIDATES_PER_FEED
    newest_per_feed = (
        select(
            ContentItem.id,
            func.row_number()
            .over(
                partition_by=func.coalesce(ContentItem.feed_id, ContentItem.source_id),
                order_by=(_dated().desc(), ContentItem.id),
            )
            .label("rn"),
        )
        .where(
            from_user_feeds(source_ids, feed_ids),
            ContentItem.fetched_at >= cutoff,
            visible_item_filter(user.id),
            not_blocked_filter(),
            ContentItem.rankable.is_(True),
            _recent_enough(),
        )
        .subquery()
    )
    result = await session.execute(
        select(ContentItem)
        .join(newest_per_feed, newest_per_feed.c.id == ContentItem.id)
        .where(newest_per_feed.c.rn <= cap if cap > 0 else true())
        .order_by(_dated().desc(), ContentItem.id)
        .limit(settings_.digest_candidate_limit)
    )
    return [item for item in result.scalars().all() if not is_promotion(item)]


async def summarize_placed(
    user: User, items: list[ContentItem], session: AsyncSession | None = None
) -> int:
    """LLM summaries for a digest's items, within the plan's daily allowance (#172).

    A reader's own key (#255) is used instead when they have one, and those
    summaries don't count against the allowance.
    """
    from app.services import entitlements
    from app.services.llm.user_keys import summarizer_for
    from app.services.summarization.lazy import ensure_llm_summaries

    limit = get_settings().digest_llm_summary_limit
    own = await summarizer_for(session, user.id) if session is not None else None
    if own is not None:
        return await ensure_llm_summaries(items, limit=limit, summarizer=own)
    left = await entitlements.remaining_today(user, entitlements.LLM_SUMMARIES)
    if left is not None:
        limit = min(limit, left)
    calls = await ensure_llm_summaries(items, limit=limit)
    await entitlements.record_use(user, entitlements.LLM_SUMMARIES, calls)
    return calls


def fitting_candidates(rows: list[tuple], minutes: int | None) -> list[tuple]:
    return rows if minutes is None else [row for row in rows if _minutes(row[0]) <= minutes]


async def build_digest(user: User, session: AsyncSession) -> Digest:
    # Determine time window
    if user.digest_frequency == "weekly":
        cutoff = datetime.now(UTC) - timedelta(days=7)
    else:
        cutoff = datetime.now(UTC) - timedelta(hours=24)

    # Sources sharing a feed with any of the user's active sources (#108): a
    # public item is stored once, under whichever subscriber's source ingested
    # it first, so filtering by the user's own source ids missed it.
    from app.services.feed_identity import (
        equivalent_source_ids,
        user_feed_ids,
    )

    source_ids = await equivalent_source_ids(session, user.id)
    feed_ids = await user_feed_ids(session, user.id)

    if source_ids or feed_ids:
        content_items = await _candidates(user, source_ids, feed_ids, cutoff, session)
    else:
        content_items = []

    # Per-user language filter (UX-15): empty prefs = no filter; items with
    # unknown language are never dropped (the filter is for what you DO want).
    wanted_langs = [str(lang).lower() for lang in (user.preferred_languages or [])]
    if wanted_langs:
        content_items = [
            item
            for item in content_items
            if item.language is None or str(item.language).lower() in wanted_langs
        ]

    from app.services.ingestion.backfill import cap_per_source

    async def unread_recent(seen: set) -> list[ContentItem]:
        rows = await _quiet_day_fallback(user, source_ids, feed_ids, session)
        rows = [item for item in rows if item.id not in seen]
        if wanted_langs:
            rows = [
                item
                for item in rows
                if item.language is None or str(item.language).lower() in wanted_langs
            ]
        return cap_per_source(rows, CANDIDATES_PER_FEED)

    fallback_labels: dict[uuid.UUID, str] = {}
    if not content_items and (source_ids or feed_ids):
        content_items = await unread_recent(set())
        fallback_labels = {item.id: QUIET_FALLBACK_LABEL for item in content_items}
        if content_items:
            logger.info(f"Quiet day for {user.id}: {len(content_items)} catch-up items")
    elif (source_ids or feed_ids) and await _has_interests(user, session):
        # Good unread items compete with today's: a day's new posts alone rarely
        # hold enough that a reader with specific interests wants.
        older = await unread_recent({item.id for item in content_items})
        fallback_labels = {item.id: CATCH_UP_LABEL for item in older}
        content_items = [*content_items, *older]

    followed_ids = {item.id for item in content_items}
    # Serendipity candidates: interest-adjacent discovery, not recent-random.
    serendipity_count = max(5, math.ceil(len(content_items) * 0.10))
    serendipity_items = (
        await _select_serendipity_candidates(
            user, source_ids, cutoff, serendipity_count, session, feed_ids=feed_ids
        )
        if user.serendipity_percentage
        else []
    )

    # Collaborative warmup for new users
    user_age_days = (datetime.now(UTC) - user.created_at.replace(tzinfo=UTC)).days
    if (
        user.serendipity_percentage
        and user_age_days < NEW_USER_THRESHOLD_DAYS
        and len(content_items) < 10
    ):
        try:
            from app.services.cold_start.collaborative import get_collaborative_warmup_items

            warmup_items = await get_collaborative_warmup_items(user, limit=10, session=session)
            existing_ids = {item.id for item in content_items}
            for w in warmup_items:
                if w.id not in existing_ids:
                    content_items.append(w)
                    existing_ids.add(w.id)
            logger.info(
                f"Added {len(warmup_items)} collaborative warmup items for new user {user.id}"
            )
        except Exception as e:
            logger.warning(f"Collaborative warmup failed (non-fatal): {e}")

    primary_ids = {item.id for item in content_items}
    serendipity_items = [item for item in serendipity_items if item.id not in primary_ids]
    all_items = content_items + serendipity_items
    pool = {item.id for item in all_items}
    considered = len(pool)
    if not all_items:
        logger.warning(f"No content items found for user {user.id} digest")

    if serendipity_items:
        await session.execute(
            insert(UserContentInteraction)
            .values(
                [
                    {"user_id": user.id, "content_item_id": item.id, "was_suggested": True}
                    for item in serendipity_items
                ]
            )
            .on_conflict_do_nothing(constraint="uq_user_content")
        )

    from app.services.entitlements import pro_features

    pending: dict[uuid.UUID, list[ContentItem]] = {}
    all_items, story_payloads = await _synthesize_topic_clusters(
        all_items, session, briefing=False, pending=pending
    )

    # Rank everything first and limit each feed afterwards: capping before
    # ranking kept a feed's newest items, not its best.
    limit = max(user.digest_max_items * 3, 60)
    per_feed = get_settings().digest_per_source_cap
    serendipity_ids = {item.id for item in serendipity_items}
    with timed_stage("rank"):
        everything = await rank_content_for_user(user, all_items, session, limit=len(all_items))
    for item, _prs, breakdown in everything:
        if item.id in serendipity_ids:
            breakdown["_serendipity_candidate"] = True
    matched, unknown = calibrate_relevance(everything)
    judged_off_topic = {r[0].id for r in everything} - {r[0].id for r in [*matched, *unknown]}
    # Discard only individually impossible reads before the per-feed cap.
    # A lower-ranked four-minute story can now survive three long ones.
    matched = fitting_candidates(matched, user.digest_minutes)
    unknown = fitting_candidates(unknown, user.digest_minutes)
    ranked = cap_per_source(matched, per_feed)
    if len(ranked) < user.digest_max_items:
        # Not embedded yet, so relevance is unknown: only to fill a short digest.
        ranked = cap_per_source([*ranked, *unknown], per_feed)
    ranked = ranked[:limit]
    ranked = diversify_ranked(ranked)
    if get_settings().ranking_interleaving:
        from random import Random

        from app.services.ranking.interleaving import interleave_ranked

        ranked = interleave_ranked(ranked, Random(f"interleave:{user.id}:{uuid.uuid4()}"))

    # The serendipity picks ARE the discovery section candidates (A6):
    # label them explicitly and make sure they survived the rank cutoff.
    representatives = {item.id for item in all_items}
    ranked_ids = {item.id for item, _, _ in ranked}
    for item in serendipity_items:
        if (
            item.id in representatives
            and item.id not in ranked_ids
            and item.id not in judged_off_topic
        ):
            ranked.append((item, 0.0, {"_serendipity_candidate": True}))
    ranked = cap_per_source(fitting_candidates(ranked, user.digest_minutes), per_feed)

    # Build sections
    builder = SectionBuilder(
        total_items=user.digest_max_items,
        serendipity_pct=user.serendipity_percentage,
    )
    sections = builder.build(ranked, minutes=user.digest_minutes)

    # Exploration slots (A6): sampled from digest positions 6-40 with softmax
    # propensity, behind RANKING_EXPLORATION_ENABLED. Applied after layout so
    # every exploration pick is a placed item; positions < 6 never lead anyway.
    # Freshly seeded per build so successive builds explore different slots;
    # the drawn propensity is logged on each impression for later IPW.
    from random import Random

    from app.services.ranking.learning import exploration_plan

    placed: list[tuple] = []
    for section in sections.values():
        for row in section.items:
            placed.append(row)
    # New users (first 14 days) explore even when the global flag is off
    # (CS-04): exploration is how a population-free instance learns what the
    # digest slots the user has never clicked actually mean.
    exploration_on = (
        get_settings().ranking_exploration_enabled or user_age_days < NEW_USER_THRESHOLD_DAYS
    )
    if exploration_on and len(placed) >= 6:
        rng = Random(f"explore:{user.id}:{uuid.uuid4()}")
        plan_by_index = {
            row["index"]: row for row in exploration_plan([row[1] for row in placed], rng=rng)
        }
        for index, plan_row in plan_by_index.items():
            if index < len(placed):
                breakdown = placed[index][2]
                breakdown["exploration"] = True
                breakdown["_propensity"] = plan_row["propensity"]

    # Auto-learn digest length and serendipity from engagement history
    await _adjust_digest_preferences(user, session)

    # Create digest record
    section_counts = {name: len(sec.items) for name, sec in sections.items()}
    total = sum(section_counts.values())

    selected = {row[0].id for row in placed}
    too_long = [
        item
        for item, _, _ in everything
        if user.digest_minutes
        and item.id in followed_ids
        and item.id not in judged_off_topic
        and _minutes(item) > user.digest_minutes
        and item.id not in selected
    ]
    # Exactly one reason for every omitted candidate. These are the decisions
    # made at build time, independent of future scoring or preference changes.
    finalists = {row[0].id for row in ranked}
    over = {item.id for item in too_long}
    omissions: dict[str, str] = {}
    for key in pool - selected:
        if key not in representatives:
            reason = "grouped"
        elif key in judged_off_topic:
            reason = "relevance"
        elif key in over:
            reason = "over_budget"
        elif key not in finalists:
            reason = "shortlist"
        else:
            reason = "layout"
        omissions[str(key)] = reason

    failures = await session.scalar(
        select(func.count(Source.id)).where(Source.user_id == user.id, Source.fetch_error_count > 0)
    )
    digest = Digest(
        coverage={
            "budget": user.digest_minutes,
            "considered": considered,
            "omissions": omissions,
            "reasons": dict(Counter(omissions.values())),
            "grouped": considered - len(all_items),
            "selected": total,
            "over_budget": len(too_long),
            "other": len(all_items) - total - len(too_long),
            "failed": failures,
            "outside_ids": [str(item.id) for item in too_long[:3]],
        },
        user_id=user.id,
        generated_at=datetime.now(UTC),
        delivery_method="in_app",
        section_counts=section_counts,
        total_items=total,
    )
    session.add(digest)
    await session.flush()

    if pending and pro_features(user):
        with timed_stage("briefings"):
            await _brief_selected(placed, pending, story_payloads)

    # Model summaries only for what the user will actually see (#147).
    await summarize_placed(
        user, [row[0] for section in sections.values() for row in section.items], session
    )

    # The ranker already produced each item's features, faithful contributions,
    # explanation and topic phrase from the same computation that scored it
    # (#129, #143); the digest stores them as they are.
    from app.services.ranking.contract import SIGNALS
    from app.services.ranking.learning import RANKER_VERSION

    position = 0
    for section_name, section in sections.items():
        for item, prs, breakdown in section.items:
            clean_breakdown = {k: v for k, v in breakdown.items() if not k.startswith("_")}
            if getattr(item, "discovered_via", None):
                clean_breakdown["discovered_via"] = item.discovered_via
            if item.id in fallback_labels:
                clean_breakdown["fallback_reason"] = fallback_labels[item.id]
            numeric = {
                key: float(value)
                for key, value in clean_breakdown.items()
                if key in SIGNALS and isinstance(value, int | float)
            }
            story = story_payloads.get(item.id)
            if story:
                clean_breakdown["perspectives"] = story["perspectives"]
                if story.get("story_briefing"):
                    clean_breakdown["story_briefing"] = story["story_briefing"]
            di = DigestItem(
                digest_id=digest.id,
                content_item_id=item.id,
                position=position,
                section=section_name,
                prs_score=prs,
                signal_breakdown=clean_breakdown,
            )
            session.add(di)
            session.add(
                DigestImpression(
                    user_id=user.id,
                    content_item_id=item.id,
                    digest_id=digest.id,
                    section=section_name,
                    position=position,
                    score=float(prs),
                    features_json=numeric,
                    weights_version=RANKER_VERSION,
                    exploration=bool(clean_breakdown.get("exploration")),
                    propensity=float(breakdown.get("_propensity", 1.0)),
                    team=breakdown.get("_team"),
                )
            )
            position += 1

    await _surface_batch(session, user.id, placed)
    await session.flush()

    # For new users (first 14 days): generate conversational feedback prompts
    if user_age_days < NEW_USER_THRESHOLD_DAYS and total > 0:
        await _generate_feedback_prompts(digest, sections, user_age_days, session)
        await session.flush()

    logger.info(f"Built digest {digest.id} for user {user.id}: {total} items")
    return digest


def diversify_ranked(ranked: list[tuple]) -> list[tuple]:
    """MMR re-rank of the scored candidates before section layout (#148).

    Trades a little score for variety (lambda 0.7), drops near-duplicates
    (cosine >= 0.92) that story clustering missed, and caps any one topic at
    30% of the candidates. No "novelty share" swap-ins here: exploration
    slots already do that, with logged propensities.

    Scores are stretched to 0-1 first. Raw scores differ by about 0.1 while
    similarities differ by about 0.6, so unscaled the variety term decided the
    order and preferred whatever was least like the reader's interests.
    """
    import numpy as np

    from app.services.ranking.interests import diversify

    if len(ranked) < 3:
        return ranked
    vectors = []
    for item, _, _ in ranked:
        raw = getattr(item, "embedding", None)
        vec = None if raw is None else np.asarray(raw, dtype=np.float32)
        vectors.append(vec if vec is not None and float(np.linalg.norm(vec)) > 1e-8 else None)
    scores = [float(prs) for _, prs, _ in ranked]
    low, spread = min(scores), max(scores) - min(scores)
    return diversify(
        ranked,
        scores=[(score - low) / spread if spread > 1e-9 else 1.0 for score in scores],
        vectors=vectors,
        clusters=[(item.topic_clusters or [None])[0] for item, _, _ in ranked],
        lam=0.7,
        cluster_cap=0.3,
        novelty_share=0.0,
        near_dup=0.92,
    )


async def _synthesize_topic_clusters(
    items: list[ContentItem],
    session: AsyncSession,
    *,
    briefing: bool = True,
    pending: dict[uuid.UUID, list[ContentItem]] | None = None,
) -> tuple[list[ContentItem], dict[uuid.UUID, dict]]:
    """
    UX-09: cluster same-story items (embedding cosine, title-token overlap for
    no-embedding pairs), keep one primary card per story and attach the other
    sources as `perspectives`. LLM briefing is cached; without one the
    perspectives list is the fallback rendering.

    `briefing=False` defers model work until placement and keeps the clustering and the perspectives
    but writes no LLM briefing.

    Returns (kept_items, {primary_id: {"perspectives": [...], "story_briefing": str|None}}).
    The stored `summary_brief` on the (shared) content row is never touched:
    a cluster briefing would otherwise leak into other users' digests and
    poison the synthesis cache key on later builds (CodeRabbit).
    """
    if len(items) < 2:
        return items, {}

    from app.services.digest.synthesis import cluster_stories

    clusters = cluster_stories(items)

    kept_items: list[ContentItem] = []
    story_payloads: dict[uuid.UUID, dict] = {}
    dropped = 0

    for cluster in clusters:
        primary = items[cluster[0]]
        kept_items.append(primary)
        if len(cluster) < 2:
            continue

        story_payloads[primary.id] = {
            "perspectives": [
                {
                    "title": items[idx].title,
                    "url": items[idx].url,
                    "source_id": str(items[idx].source_id) if items[idx].source_id else None,
                }
                for idx in cluster[1:]
            ],
            "story_briefing": None,
        }
        dropped += len(cluster) - 1
        group = [items[idx] for idx in cluster[:5]]
        if pending is not None:
            pending[primary.id] = group
        if briefing:
            story_payloads[primary.id]["story_briefing"] = await _brief_group(group)

    if dropped > 0:
        logger.info(f"Story synthesis folded {dropped} same-story items into cards")
    await session.flush()
    return kept_items, story_payloads


async def _surface_batch(session: AsyncSession, user_id: uuid.UUID, placed: list[tuple]) -> None:
    if not placed:
        return
    statement = insert(UserContentInteraction).values(
        [
            {
                "user_id": user_id,
                "content_item_id": item.id,
                "surfaced_in_digest": True,
                "prs_score": score,
            }
            for item, score, _ in placed
        ]
    )
    await session.execute(
        statement.on_conflict_do_update(
            constraint="uq_user_content",
            set_={"surfaced_in_digest": True, "prs_score": statement.excluded.prs_score},
        )
    )


async def _brief_selected(placed, pending, payloads) -> None:
    """A single latency allowance for all optional briefings, in display order."""
    try:
        async with asyncio.timeout(6):
            for item, _, _ in placed:
                group = pending.get(item.id)
                if group:
                    payloads[item.id]["story_briefing"] = await _brief_group(group)
    except TimeoutError:
        logger.info("Briefing deadline reached, keeping source links")


async def _brief_group(items: list[ContentItem]) -> str | None:
    primary = items[0]
    if any(item.owner_user_id for item in items):
        return None
    cluster = range(len(items))
    # Cached LLM briefing (optional polish — the card ships either way).
    briefs = "\n\n".join(f"- {items[idx].summary_brief or items[idx].title}" for idx in cluster[:5])
    cache_key = f"synth:{hashlib.sha256(briefs.encode()).hexdigest()[:32]}"
    try:
        from app.utils.cache import cache_get, cache_set

        synthesized = await cache_get(cache_key)
        if synthesized is None:
            from app.services.summarization.groq_client import LLMSummarizer
            from app.services.summarization.groq_client import SummarizationResult as SR

            summarizer = LLMSummarizer()
            pseudo_results = [
                SR(
                    headline=items[idx].summary_headline or items[idx].title,
                    brief=items[idx].summary_brief or "",
                    detailed=items[idx].summary_detailed or "",
                    depth_score=items[idx].content_depth_score or 0.5,
                    is_original_reporting=items[idx].is_original_reporting or False,
                    has_citations=items[idx].has_citations,
                    topic_clusters=items[idx].topic_clusters or [],
                    reading_time_minutes=items[idx].reading_time_minutes or 5,
                )
                for idx in cluster[:5]
            ]
            topic_label = (primary.topic_clusters or [primary.title])[0]
            logger.info("pipeline stage=briefing model_requests=1")
            synthesized = await summarizer.synthesize_topic(pseudo_results, topic_label)
            if synthesized:
                await cache_set(cache_key, synthesized, ttl_seconds=7 * 24 * 3600)
        return synthesized or None
    except Exception as e:
        logger.debug(f"Synthesis failed (non-fatal): {e}")

    return None


_EARLY_PROMPTS: list[dict] = [
    {
        "type": "depth_level",
        "text": "Was today's content the right depth, or would you prefer more in-depth analysis?",
    },
    {
        "type": "topic_accuracy",
        "text": "Did today's digest match your interests, or did anything feel off-topic?",
    },
    {
        "type": "source_quality",
        "text": "Were the sources today high quality and trustworthy for you?",
    },
    {"type": "depth_level", "text": "Were the articles too long, too short, or just right?"},
    {"type": "topic_accuracy", "text": "Was there a topic today you'd like to see more of?"},
    {
        "type": "source_quality",
        "text": "Did you discover any new sources today that you'd like to follow?",
    },
]


async def _generate_feedback_prompts(
    digest: Digest,
    sections: dict,
    user_age_days: int,
    session: AsyncSession,
) -> None:
    """
    For users in their first 14 days, attach 2–3 targeted conversational prompts per digest.
    Rotates through _EARLY_PROMPTS based on digest count so questions vary each day.
    """
    # Count existing prompts for this user's digests to pick the next in rotation
    from sqlalchemy import func as sa_func

    prompt_count_result = await session.execute(
        select(sa_func.count(DigestFeedbackPrompt.id))
        .join(Digest, DigestFeedbackPrompt.digest_id == Digest.id)
        .where(Digest.user_id == digest.user_id)
    )
    existing_count = prompt_count_result.scalar() or 0

    # Dismissal must stick across digests (UX-07): a prompt type the user
    # dismissed once never rotates back in (CodeRabbit).
    dismissed_result = await session.execute(
        select(DigestFeedbackPrompt.prompt_type)
        .join(Digest, DigestFeedbackPrompt.digest_id == Digest.id)
        .where(Digest.user_id == digest.user_id, DigestFeedbackPrompt.dismissed.is_(True))
    )
    dismissed_types = {row[0] for row in dismissed_result.all()}
    pool = [p for p in _EARLY_PROMPTS if p["type"] not in dismissed_types]
    if not pool:
        return  # everything dismissed — stop prompting entirely

    num_prompts = 3 if user_age_days < 7 else 2
    # Pick a content item from the first section to anchor one of the prompts
    anchor_item_id = None
    for section in sections.values():
        if section.items:
            anchor_item_id = section.items[0][0].id  # (content, prs, breakdown)[0].id
            break

    for i in range(num_prompts):
        prompt_def = pool[(existing_count + i) % len(pool)]
        prompt = DigestFeedbackPrompt(
            digest_id=digest.id,
            content_item_id=anchor_item_id if i == 0 else None,
            prompt_text=prompt_def["text"],
            prompt_type=prompt_def["type"],
        )
        session.add(prompt)


async def _adjust_digest_preferences(user: User, session: AsyncSession) -> None:
    """
    Auto-learn digest length from engagement history and serendipity level
    from topical diversity. Writes back to user row if adjustments are made.
    """
    try:
        await _learn_digest_length(user, session)

        # Measure topical diversity over last 14 days for serendipity adjustment
        diversity_cutoff = datetime.now(UTC) - timedelta(days=14)
        from sqlalchemy import text as sql_text

        div_result = await session.execute(
            sql_text(
                """
                SELECT COUNT(DISTINCT topic) as topic_count, COUNT(*) as total
                FROM (
                    SELECT jsonb_array_elements_text(ci.topic_clusters) as topic
                    FROM content_items ci
                    JOIN user_content_interactions uci ON ci.id = uci.content_item_id
                    WHERE uci.user_id = :uid
                      AND uci.created_at >= :cutoff
                      AND uci.read_completion_pct >= 0.5
                ) t
            """
            ),
            {"uid": str(user.id), "cutoff": diversity_cutoff},
        )
        div_row = div_result.fetchone()
        if div_row and div_row[1] > 10:
            diversity_ratio = div_row[0] / max(1, div_row[1])
            # Narrow focus (low diversity) → boost serendipity; broad → reduce slightly
            if diversity_ratio < 0.3 and 0 < user.serendipity_percentage < 25:
                user.serendipity_percentage = min(25, user.serendipity_percentage + 3)
                logger.info(
                    f"Increased serendipity to {user.serendipity_percentage}% for user {user.id}"
                )
            elif diversity_ratio > 0.6 and user.serendipity_percentage > 10:
                user.serendipity_percentage = max(10, user.serendipity_percentage - 2)

        await session.flush()
    except Exception as e:
        logger.warning(f"digest preference adjustment failed (non-fatal): {e}")


async def _learn_digest_length(user: User, session: AsyncSession) -> None:
    """UX-02: N = clamp(1.25 · EMA(opened per digest), 5, 30) unless locked.

    Runs before the current digest row is created, so the window only covers
    past digests. The learned length applies to the next build.
    """
    from app.services.digest.length import EMA_WINDOW, ema_opened_per_digest, target_digest_length

    if user.digest_length_locked:
        return

    digests_result = await session.execute(
        select(Digest.id)
        .where(Digest.user_id == user.id)
        .order_by(Digest.generated_at.desc())
        .limit(EMA_WINDOW)
    )
    digest_ids = [row[0] for row in digests_result.all()]
    if not digest_ids:
        return

    from sqlalchemy import and_

    opened_result = await session.execute(
        select(DigestImpression.digest_id, func.count(func.distinct(UserContentInteraction.id)))
        .join(
            UserContentInteraction,
            and_(
                UserContentInteraction.user_id == user.id,
                UserContentInteraction.content_item_id == DigestImpression.content_item_id,
                UserContentInteraction.opened_at.isnot(None),
            ),
        )
        .where(DigestImpression.digest_id.in_(digest_ids))
        .group_by(DigestImpression.digest_id)
    )
    opened_by_digest = {row[0]: int(row[1]) for row in opened_result.all()}

    # oldest → newest, matching the EMA's direction
    ordered_counts = [
        float(opened_by_digest.get(digest_id, 0)) for digest_id in reversed(digest_ids)
    ]
    ema = ema_opened_per_digest(ordered_counts)
    target = target_digest_length(ema, current=user.digest_max_items, locked=False)
    if target != user.digest_max_items:
        user.digest_max_items = target
        logger.info(f"Auto-adjusted digest length to {target} for user {user.id}")

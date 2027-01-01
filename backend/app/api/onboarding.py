from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.ranking import OnboardingRequest
from app.services.cold_start.onboarding import SampleRating as ServiceSampleRating
from app.services.cold_start.onboarding import process_onboarding
from app.utils.logging import get_logger

router = APIRouter(prefix="/onboarding", tags=["onboarding"])
logger = get_logger(__name__)


class ExpandInterestsRequest(BaseModel):
    interest_text: str = Field(..., min_length=3, max_length=4000)


@router.post("/expand-interests")
async def expand_interests(
    body: ExpandInterestsRequest,
    current_user: User = Depends(get_current_user),
) -> dict:
    """CS-01 step 1: the topics in the reader's text, and related `suggestions`
    they can add. Only their own words are preselected; the flow works the same
    without an LLM."""
    from app.services import entitlements
    from app.services.cold_start.onboarding import _fallback_topic_extract
    from app.services.cold_start.taxonomy import suggested_topics
    from app.services.summarization.groq_client import LLMSummarizer

    ideas: list[str] = []
    try:
        if await entitlements.take(current_user, entitlements.LLM_SUMMARIES):
            ideas = await LLMSummarizer().expand_interests(body.interest_text)
    except Exception as e:
        logger.info(f"Interest expansion fell back to keywords: {e}")
    topics = _fallback_topic_extract(body.interest_text)
    return {
        "topics": topics,
        "suggestions": suggested_topics(body.interest_text, topics, ideas),
    }


class CalibrationRating(BaseModel):
    rating: int  # 1 = more like this, -1 = less like this


@router.get("/calibration")
async def get_calibration_items(
    limit: int = 10,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """CS-03: a diverse sample of the user's freshly ingested items for quick
    ratings after the first backfill."""
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select

    from app.models.content import ContentItem
    from app.services.cold_start.calibration import select_calibration_items
    from app.services.feed_identity import (
        equivalent_source_ids,
        from_user_feeds,
        user_feed_ids,
        visible_item_filter,
    )

    # Same-feed sources of other subscribers hold shared items too (#108).
    source_ids = await equivalent_source_ids(session, current_user.id)
    feed_ids = await user_feed_ids(session, current_user.id)
    if not source_ids and not feed_ids:
        return []

    cutoff = datetime.now(UTC) - timedelta(days=7)
    items_result = await session.execute(
        select(ContentItem)
        .where(
            from_user_feeds(source_ids, feed_ids),
            ContentItem.fetched_at >= cutoff,
            ContentItem.rankable.is_(True),
            visible_item_filter(current_user.id),
        )
        .order_by(ContentItem.fetched_at.desc())
        .limit(100)
    )
    items = list(items_result.scalars().all())
    if not items:
        return []

    k = max(8, min(12, limit))
    picks = select_calibration_items([item.embedding for item in items], k=k)
    return [
        {
            "id": str(items[p.index].id),
            "title": items[p.index].title,
            "url": items[p.index].url,
            "topic_clusters": items[p.index].topic_clusters or [],
            "reading_time_minutes": items[p.index].reading_time_minutes,
        }
        for p in picks
    ]


@router.post("/calibration/{content_id}")
async def rate_calibration_item(
    content_id: uuid.UUID,
    body: CalibrationRating,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Rate a calibration item; matching clusters update immediately (CS-03)."""
    from sqlalchemy import select

    from app.models.content import ContentItem, UserContentInteraction
    from app.models.interest_graph import InterestNode
    from app.services.cold_start.taxonomy import interest_topics
    from app.services.interest_graph.updater import _update_source_trust

    if body.rating not in (1, -1):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="rating must be 1 or -1"
        )

    from app.services.feed_identity import visible_item_filter

    # Another user's private item is "not found" (#167).
    item_result = await session.execute(
        select(ContentItem).where(
            ContentItem.id == content_id, visible_item_filter(current_user.id)
        )
    )
    item = item_result.scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Content item not found")

    # Reinforce/suppress every cluster node the item belongs to. The wizard
    # asks for ratings before onboarding has created the user's nodes (#149),
    # so a thumbs-up on a topic without a node creates it at the weight a
    # confirmed onboarding topic gets; a thumbs-down only lowers existing ones.
    delta = 0.25 if body.rating == 1 else -0.25
    updated = 0
    created = 0
    for label in interest_topics(item):
        node_result = await session.execute(
            select(InterestNode).where(
                InterestNode.user_id == current_user.id,
                InterestNode.topic_label == label,
            )
        )
        node = node_result.scalar_one_or_none()
        if node is None:
            if body.rating != 1:
                continue
            from app.utils.embeddings import get_embedding_service

            embedding = await get_embedding_service().encode_single(label)
            session.add(
                InterestNode(
                    user_id=current_user.id,
                    topic_label=label,
                    topic_embedding=embedding,
                    weight=0.6,
                )
            )
            created += 1
            continue
        node.weight = max(0.0, min(1.0, node.weight + delta))
        updated += 1

    # Keep the rating itself: the ranker compares new articles with the ones a
    # reader liked or disliked, whatever their topics are called.
    interaction = (
        await session.execute(
            select(UserContentInteraction).where(
                UserContentInteraction.user_id == current_user.id,
                UserContentInteraction.content_item_id == item.id,
            )
        )
    ).scalar_one_or_none()
    if interaction is None:
        interaction = UserContentInteraction(user_id=current_user.id, content_item_id=item.id)
        session.add(interaction)
    interaction.explicit_rating = body.rating
    # The topics above already carry this rating; a later read adds only the change.
    signal = 1.0 if body.rating == 1 else -0.8
    before = interaction.graph_signal_applied
    await _update_source_trust(interaction, item, signal - (before or 0.0), before is None, session)
    interaction.graph_signal_applied = signal

    await session.flush()
    return {"status": "ok", "clusters_updated": updated, "clusters_created": created}


@router.post("", status_code=status.HTTP_200_OK)
async def complete_onboarding(
    body: OnboardingRequest,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    if current_user.onboarding_complete:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Onboarding already completed",
        )

    sample_ratings = [
        ServiceSampleRating(
            article_url=r.article_url,
            title=r.title,
            rating=r.rating,
        )
        for r in body.sample_ratings
    ]

    await process_onboarding(
        user=current_user,
        interest_text=body.interest_text,
        sample_ratings=sample_ratings,
        source_opml=body.source_opml,
        session=session,
        confirmed_topics=body.confirmed_topics,
    )
    await session.commit()

    return {"status": "ok", "message": "Onboarding complete"}


@router.post("/first-digest", response_model=dict)
async def start_first_digest_endpoint(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Fetch the user's sources now and build the first digest when ready (#102).

    Idempotent: calling it again returns the current status without
    re-triggering the fetch.
    """
    from app.services.cold_start.first_digest_flow import first_digest_status, start_first_digest

    started = await start_first_digest(current_user.id)
    status_ = await first_digest_status(session, current_user.id)
    return {"started": started, **status_}


@router.get("/first-digest/status", response_model=dict)
async def first_digest_status_endpoint(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    from app.services.cold_start.first_digest_flow import first_digest_status

    return await first_digest_status(session, current_user.id)

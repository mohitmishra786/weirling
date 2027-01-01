from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import get_current_user
from app.config import get_settings
from app.database import get_db
from app.models.content import ContentItem, UserContentInteraction
from app.models.interest_graph import InterestNode
from app.models.user import User
from app.schemas.content import UserContentInteractionCreate, UserContentInteractionRead
from app.schemas.ranking import InterestAdjustment
from app.services.interest_graph.graph import InterestGraphManager
from app.utils.cache import cache_get, cache_set
from app.utils.logging import get_logger
from app.utils.ratelimit import RateLimiter

router = APIRouter(prefix="/feedback", tags=["feedback"])
logger = get_logger(__name__)
graph_manager = InterestGraphManager()
_settings = get_settings()
feedback_rate_limit = RateLimiter(
    max_requests=_settings.rate_limit_feedback_per_minute,
    window_seconds=60,
    scope="feedback",
)


@router.post(
    "/interaction",
    response_model=UserContentInteractionRead,
    dependencies=[Depends(feedback_rate_limit)],
)
async def record_interaction(
    body: UserContentInteractionCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserContentInteractionRead:
    # Verify content exists
    content_result = await session.execute(
        select(ContentItem).where(ContentItem.id == body.content_item_id)
    )
    content = content_result.scalar_one_or_none()
    if not content:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Content item not found")

    is_demo = current_user.is_demo
    if is_demo:
        session_id = (
            getattr(request.state, "session_id", None)
            or request.headers.get("x-session-id")
            or "demo_session"
        )
        sandbox_key = f"demo_sandbox:{session_id}:interaction:{body.content_item_id}"
        existing = await cache_get(sandbox_key) or {}
        now_dt = datetime.now(UTC)
        now_str = now_dt.isoformat()

        read_completion_pct = (
            body.read_completion_pct
            if body.read_completion_pct is not None
            else existing.get("read_completion_pct")
        )
        time_on_page_seconds = (
            body.time_on_page_seconds
            if body.time_on_page_seconds is not None
            else existing.get("time_on_page_seconds")
        )
        explicit_rating = (
            body.explicit_rating
            if body.explicit_rating is not None
            else existing.get("explicit_rating")
        )
        explicit_rating_reason = (
            body.explicit_rating_reason
            if body.explicit_rating_reason is not None
            else existing.get("explicit_rating_reason")
        )
        saved = bool(body.saved or existing.get("saved", False))
        skipped = bool(body.skipped or existing.get("skipped", False))

        item_id = existing.get("id") or str(uuid.uuid4())
        data = {
            "id": item_id,
            "user_id": str(current_user.id),
            "content_item_id": str(body.content_item_id),
            "prs_score": existing.get("prs_score"),
            "was_suggested": existing.get("was_suggested", False),
            "surfaced_in_digest": existing.get("surfaced_in_digest", False),
            "read_completion_pct": read_completion_pct,
            "time_on_page_seconds": time_on_page_seconds,
            "explicit_rating": explicit_rating,
            "explicit_rating_reason": explicit_rating_reason,
            "saved": saved,
            "skipped": skipped,
            "created_at": existing.get("created_at") or now_str,
        }
        await cache_set(sandbox_key, data, ttl_seconds=86400)
        return UserContentInteractionRead.model_validate(data)

    # Upsert interaction
    existing_result = await session.execute(
        select(UserContentInteraction).where(
            UserContentInteraction.user_id == current_user.id,
            UserContentInteraction.content_item_id == body.content_item_id,
        )
    )
    interaction = existing_result.scalar_one_or_none()
    from app.services import product_metrics

    before = product_metrics.snapshot(interaction)
    # Reason effects must fire once per *stored* reason: a client retry (or a
    # later telemetry post repeating the reason) re-enters this upsert, and
    # blindly re-applying the mapped deltas would compound them (CodeRabbit).
    previous_reason = interaction.explicit_rating_reason if interaction else None

    if interaction:
        if body.read_completion_pct is not None:
            interaction.read_completion_pct = body.read_completion_pct
        if body.time_on_page_seconds is not None:
            interaction.time_on_page_seconds = body.time_on_page_seconds
        if body.scroll_depth_pct is not None:
            interaction.scroll_depth_pct = body.scroll_depth_pct
        if body.active_time_seconds is not None:
            interaction.active_time_seconds = body.active_time_seconds
        if body.reached_end:
            interaction.reached_end = True
        if body.explicit_rating is not None:
            interaction.explicit_rating = body.explicit_rating
        if body.explicit_rating_reason is not None:
            interaction.explicit_rating_reason = body.explicit_rating_reason
        if body.saved:
            interaction.saved = True
            if interaction.saved_at is None:
                interaction.saved_at = datetime.now(UTC)
        if body.skipped:
            interaction.skipped = True
        # An open is an open — record opened_at on first non-skipped interaction,
        # regardless of completion. (Previously opened_at was only set when
        # read_completion_pct was truthy, skewing the /content/history and
        # time-of-day-learning queries.)
        if not interaction.opened_at and not body.skipped:
            interaction.opened_at = datetime.now(UTC)
        # Set saved_read_at when a previously saved article is fully read
        if (
            interaction.saved
            and body.read_completion_pct is not None
            and body.read_completion_pct >= 0.9
            and interaction.saved_read_at is None
        ):
            interaction.saved_read_at = datetime.now(UTC)
        # A genuine re-read: this write indicates completion, but the article was
        # already completed in a prior session. Counting every high-completion
        # write (old behavior) inflated re_read_count when the reader merely
        # flushed telemetry twice.
        if (
            body.read_completion_pct is not None
            and body.read_completion_pct >= 0.85
            and interaction.read_completion_pct is not None
            and interaction.read_completion_pct >= 0.85
            and (interaction.reached_end or body.reached_end)
            # Only count if the prior completion happened in a different session
            # than this one — i.e. there is a meaningful gap since opened_at.
            and (
                interaction.opened_at is None
                or (datetime.now(UTC) - interaction.opened_at).total_seconds() > 300
            )
        ):
            interaction.re_read_count = (interaction.re_read_count or 0) + 1
    else:
        interaction = UserContentInteraction(
            user_id=current_user.id,
            content_item_id=body.content_item_id,
            read_completion_pct=body.read_completion_pct,
            time_on_page_seconds=body.time_on_page_seconds,
            scroll_depth_pct=body.scroll_depth_pct,
            active_time_seconds=body.active_time_seconds,
            reached_end=body.reached_end,
            explicit_rating=body.explicit_rating,
            explicit_rating_reason=body.explicit_rating_reason,
            saved=body.saved,
            saved_at=datetime.now(UTC) if body.saved else None,
            skipped=body.skipped,
            opened_at=datetime.now(UTC) if not body.skipped else None,
        )
        session.add(interaction)

    await session.flush()

    # Reason tags carry documented side effects (UX-06 mapping): a cluster
    # weight change on the item's top topic and/or a source-trust nudge.
    # Applied only when the stored reason changes, so retries are free; a
    # *changed* reason applies its own effect (no inverse-delta of the old
    # one — clamping may have discarded part of it).
    if body.explicit_rating_reason is not None and body.explicit_rating_reason != previous_reason:
        await _apply_reason_effects(content, body.explicit_rating_reason, current_user.id, session)
        await session.flush()

    await product_metrics.track_interaction(session, before, interaction)
    if body.digest_id and body.explicit_rating in (-1, 1):
        await product_metrics.edition_rating(
            session,
            current_user.id,
            body.digest_id,
            body.content_item_id,
            body.explicit_rating == 1,
        )

    # A bare outbound click carries no reading signal: without completion or
    # time it would be learned as a bounce. Wait for the return answer (#157).
    if body.opened_externally and not _carries_signal(body):
        return UserContentInteractionRead.model_validate(interaction)

    # Enqueue interest graph update
    from app.workers.tasks.update_interest_graph import update_interest_graph_for_interaction

    update_interest_graph_for_interaction.delay(str(interaction.id))

    return UserContentInteractionRead.model_validate(interaction)


def _carries_signal(body: UserContentInteractionCreate) -> bool:
    return any(
        (
            body.read_completion_pct is not None,
            body.time_on_page_seconds is not None,
            body.active_time_seconds is not None,
            body.scroll_depth_pct is not None,
            body.reached_end,
            body.explicit_rating is not None,
            body.saved,
            body.skipped,
        )
    )


async def _apply_reason_effects(
    content: ContentItem,
    reason: str,
    user_id: uuid.UUID,
    session: AsyncSession,
) -> None:
    from app.services.ranking.feedback_map import reason_effect

    effect = reason_effect(reason)
    if effect is None:
        return

    if effect.cluster_weight_delta and content.topic_clusters:
        # The mapping contract applies the delta to the item's TOP cluster,
        # defined as topic_clusters[0] (the summarizer emits the primary
        # label first) — not to every matching node (CodeRabbit).
        result = await session.execute(
            select(InterestNode).where(
                InterestNode.user_id == user_id,
                InterestNode.topic_label == content.topic_clusters[0],
            )
        )
        for node in result.scalars().all():
            node.weight = max(0.0, min(1.0, node.weight + effect.cluster_weight_delta))

    if effect.source_trust_delta and content.source_id is not None:
        from app.models.source import Source

        src_result = await session.execute(select(Source).where(Source.id == content.source_id))
        source = src_result.scalar_one_or_none()
        if source is not None:
            source.trust_weight = max(
                0.0, min(1.0, source.trust_weight + effect.source_trust_delta)
            )


@router.get("/interaction/{content_id}", response_model=UserContentInteractionRead | None)
async def get_interaction(
    content_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserContentInteractionRead | None:
    """Return the current user's interaction record for a content item, if any."""
    is_demo = current_user.is_demo
    if is_demo:
        session_id = (
            getattr(request.state, "session_id", None)
            or request.headers.get("x-session-id")
            or "demo_session"
        )
        sandbox_key = f"demo_sandbox:{session_id}:interaction:{content_id}"
        sandboxed = await cache_get(sandbox_key)
        if sandboxed:
            return UserContentInteractionRead.model_validate(sandboxed)

    result = await session.execute(
        select(UserContentInteraction).where(
            UserContentInteraction.user_id == current_user.id,
            UserContentInteraction.content_item_id == content_id,
        )
    )
    interaction = result.scalar_one_or_none()
    if interaction is None:
        return None
    return UserContentInteractionRead.model_validate(interaction)


@router.post("/rename-interest")
async def rename_interest(
    body: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Relabel one of the user's interest nodes (UX-08 interest management)."""
    from_label = str(body.get("from_label", "")).strip()
    to_label = str(body.get("to_label", "")).strip()
    if not from_label or not to_label:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="from_label and to_label are required",
        )

    result = await session.execute(
        select(InterestNode).where(
            InterestNode.user_id == current_user.id, InterestNode.topic_label == from_label
        )
    )
    node = result.scalar_one_or_none()
    if node is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interest not found")

    # Collision with an existing label merges the weights instead of failing.
    clash_result = await session.execute(
        select(InterestNode).where(
            InterestNode.user_id == current_user.id, InterestNode.topic_label == to_label
        )
    )
    clash = clash_result.scalar_one_or_none()
    if clash is not None and clash.id != node.id:
        clash.weight = max(0.0, min(1.0, clash.weight + node.weight))
        await session.delete(node)
    else:
        node.topic_label = to_label
    await session.flush()
    return {"status": "ok", "label": to_label}


@router.post("/merge-interests")
async def merge_interests(
    body: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Fold one interest node into another, summing weights (UX-08)."""
    from_label = str(body.get("from_label", "")).strip()
    into_label = str(body.get("into_label", "")).strip()
    if not from_label or not into_label:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="from_label and into_label are required",
        )
    if from_label == into_label:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="cannot merge an interest into itself",
        )

    src_result = await session.execute(
        select(InterestNode).where(
            InterestNode.user_id == current_user.id, InterestNode.topic_label == from_label
        )
    )
    src = src_result.scalar_one_or_none()
    if src is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interest not found")

    dst_result = await session.execute(
        select(InterestNode).where(
            InterestNode.user_id == current_user.id, InterestNode.topic_label == into_label
        )
    )
    dst = dst_result.scalar_one_or_none()
    if dst is None:
        # Rename-with-merge semantics: folding into a label that does not
        # exist yet is just a relabel.
        src.topic_label = into_label
    else:
        dst.weight = max(0.0, min(1.0, dst.weight + src.weight))
        await session.delete(src)
    await session.flush()
    return {"status": "ok", "into": into_label}


@router.post("/adjust-interests")
async def adjust_interests(
    body: InterestAdjustment,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    from app.models.interest_graph import InterestNode

    result = await session.execute(
        select(InterestNode).where(
            InterestNode.user_id == current_user.id,
            InterestNode.topic_label == body.topic,
        )
    )
    node = result.scalar_one_or_none()

    if body.action == "boost":
        if node:
            node.weight = min(1.0, node.weight + 0.3)
        else:
            from app.utils.embeddings import get_embedding_service

            emb = await get_embedding_service().encode_single(body.topic)
            node = InterestNode(
                user_id=current_user.id,
                topic_label=body.topic,
                topic_embedding=emb,
                weight=0.7,
            )
            session.add(node)
    elif body.action == "suppress" and node:
        node.weight = max(0.0, node.weight - 0.3)
        if body.duration_days is not None and body.duration_days > 0:
            node.suppressed_until = datetime.now(UTC) + timedelta(days=body.duration_days)
    elif body.action == "remove" and node:
        node.weight = 0.01

    await session.flush()

    from app.utils.cache import cache_delete

    await cache_delete(f"interest_vec:{current_user.id}")

    return {"status": "ok", "topic": body.topic, "action": body.action}

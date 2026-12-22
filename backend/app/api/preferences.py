from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import get_current_user
from app.database import get_db
from app.models.interest_graph import InterestEdge, InterestNode
from app.models.user import User
from app.schemas.ranking import InterestGraphEdge, InterestGraphNode, InterestGraphResponse
from app.schemas.user import UserRead, UserUpdate
from app.utils.logging import get_logger

router = APIRouter(prefix="/preferences", tags=["preferences"])
logger = get_logger(__name__)


@router.get("", response_model=UserRead)
async def get_preferences(
    current_user: User = Depends(get_current_user),
) -> UserRead:
    return UserRead.model_validate(current_user)


@router.put("", response_model=UserRead)
async def update_preferences(
    body: UserUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserRead:
    if body.display_name is not None:
        current_user.display_name = body.display_name
    if body.digest_frequency is not None:
        # Pro only to switch to it: the page resends the stored value on every
        # save, and a downgraded reader must still be able to save the rest.
        if (
            body.digest_frequency == "twice_daily"
            and current_user.digest_frequency != "twice_daily"
        ):
            from app.services.entitlements import require_pro

            require_pro(current_user, "Twice-daily digests", verb="are")
        current_user.digest_frequency = body.digest_frequency
    if body.digest_time_morning is not None:
        current_user.digest_time_morning = body.digest_time_morning
        # An explicit send-time choice overrides the learned hour until the
        # user turns auto back on (UX-03).
        current_user.send_time_locked = True
    if body.send_time_auto is not None:
        current_user.send_time_locked = not body.send_time_auto
    if "digest_minutes" in body.model_fields_set:
        current_user.digest_minutes = body.digest_minutes
    if body.digest_max_items is not None:
        current_user.digest_max_items = body.digest_max_items
        # An explicit length choice overrides the learner until the user turns
        # auto length back on (UX-02).
        current_user.digest_length_locked = True
    if body.digest_length_auto is not None:
        current_user.digest_length_locked = not body.digest_length_auto
    if body.serendipity_percentage is not None:
        current_user.serendipity_percentage = max(0, min(50, body.serendipity_percentage))
    if body.preferred_languages is not None:
        # Light validation: 2-3 char ISO-639 codes, lowercase, deduped.
        codes = []
        for raw in body.preferred_languages[:10]:
            code = str(raw).strip().lower()
            if 2 <= len(code) <= 3 and code.isalpha() and code not in codes:
                codes.append(code)
        current_user.preferred_languages = codes
    if body.timezone is not None:
        current_user.timezone = body.timezone
    if body.collaborative_opt_out is not None:
        current_user.collaborative_opt_out = body.collaborative_opt_out
    if body.weekly_email is not None:
        current_user.weekly_email = body.weekly_email
    await session.flush()
    return UserRead.model_validate(current_user)


@router.get("/interest-graph", response_model=InterestGraphResponse)
async def get_interest_graph(
    limit: int = Query(50, ge=1, le=300),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InterestGraphResponse:
    # The interest map asks for up to 300 nodes (#179); other callers keep 50.
    nodes_result = await session.execute(
        select(InterestNode)
        .where(InterestNode.user_id == current_user.id)
        .order_by(InterestNode.weight.desc())
        .limit(limit)
    )
    nodes = list(nodes_result.scalars().all())

    node_ids = {n.id for n in nodes}
    edges_result = await session.execute(
        select(InterestEdge).where(
            InterestEdge.user_id == current_user.id,
            InterestEdge.from_node_id.in_(node_ids),
            InterestEdge.to_node_id.in_(node_ids),
        )
    )
    edges = list(edges_result.scalars().all())

    node_label_map = {n.id: n.topic_label for n in nodes}
    return InterestGraphResponse(
        nodes=[
            InterestGraphNode(
                label=n.topic_label,
                weight=n.weight,
                is_core=n.is_core,
                last_reinforced_at=n.last_reinforced_at,
                reinforcement_count=n.reinforcement_count or 0,
                suppressed_until=n.suppressed_until,
            )
            for n in nodes
        ],
        edges=[
            InterestGraphEdge(
                from_label=node_label_map.get(e.from_node_id, ""),
                to_label=node_label_map.get(e.to_node_id, ""),
                weight=e.edge_weight,
            )
            for e in edges
            if e.from_node_id in node_label_map and e.to_node_id in node_label_map
        ],
    )

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DigestFeedbackPrompt(Base):
    """Conversational feedback prompts shown in early-user digests (first 14 days)."""

    __tablename__ = "digest_feedback_prompts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    digest_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("digests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content_item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_items.id", ondelete="CASCADE"), nullable=True
    )
    prompt_text: Mapped[str] = mapped_column(String, nullable=False)
    prompt_type: Mapped[str] = mapped_column(
        String, nullable=False
    )  # depth_level, source_quality, topic_accuracy
    answered: Mapped[bool] = mapped_column(Boolean, default=False)
    # User dismissed without answering (UX-07): stop re-showing this prompt.
    dismissed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    answer: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Digest(Base):
    __tablename__ = "digests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_method: Mapped[str] = mapped_column(String, default="in_app")
    coverage: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    section_counts: Mapped[dict] = mapped_column(JSONB, default=dict)
    opened: Mapped[bool] = mapped_column(Boolean, default=False)
    total_items: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class DigestImpression(Base):
    """One row every time a ranked item is shown. Training skips unread skips."""

    __tablename__ = "digest_impressions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_items.id", ondelete="CASCADE"), nullable=False
    )
    digest_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("digests.id", ondelete="CASCADE"), nullable=True
    )
    section: Mapped[str] = mapped_column(String, default="feed")
    position: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    features_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    weights_version: Mapped[str] = mapped_column(String, default="2")
    exploration: Mapped[bool] = mapped_column(Boolean, default=False)
    propensity: Mapped[float] = mapped_column(Float, default=1.0)
    viewed: Mapped[bool] = mapped_column(Boolean, default=False)
    # Team-draft interleaving (#130): "prs", "baseline" or "both".
    team: Mapped[str | None] = mapped_column(String(16), nullable=True)
    shown_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ImpressionRollup(Base):
    """Daily impression counts with no user attached (#224). Raw impressions
    older than the telemetry retention window are folded in here, then deleted."""

    __tablename__ = "impression_rollups"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    section: Mapped[str] = mapped_column(String, primary_key=True)
    team: Mapped[str] = mapped_column(String(16), primary_key=True, default="")
    exploration: Mapped[bool] = mapped_column(Boolean, primary_key=True, default=False)
    shown: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    viewed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class RankerWeightRevision(Base):
    __tablename__ = "ranker_weight_revisions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[str] = mapped_column(String, nullable=False)
    weights: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DigestItem(Base):
    __tablename__ = "digest_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    digest_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("digests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_items.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    section: Mapped[str] = mapped_column(String, nullable=False)
    prs_score: Mapped[float] = mapped_column(Float, nullable=False)
    signal_breakdown: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

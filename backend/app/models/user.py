from __future__ import annotations

import uuid
from datetime import datetime, time

from sqlalchemy import Boolean, DateTime, Integer, String, Time, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String, nullable=True)
    onboarding_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    interest_text: Mapped[str | None] = mapped_column(String, nullable=True)
    digest_frequency: Mapped[str] = mapped_column(String, default="daily")
    digest_time_morning: Mapped[time] = mapped_column(Time, default=time(7, 0))
    digest_max_items: Mapped[int] = mapped_column(Integer, default=12)
    digest_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # True once the user set digest_max_items explicitly: the length learner
    # must not clobber an explicit choice (UX-02).
    digest_length_locked: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    # True once the user set digest_time_morning explicitly: the learned
    # send-time job must not clobber it (UX-03).
    send_time_locked: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    serendipity_percentage: Mapped[int] = mapped_column(Integer, default=15)
    # ISO-639 codes the user wants to read (UX-15). Empty = no filter.
    preferred_languages: Mapped[list] = mapped_column(JSONB, default=list)
    tier: Mapped[str] = mapped_column(String, default="free")
    # Admin per-account quota overrides on hosted (#172), e.g. {"sources": 1000}.
    quota_overrides: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    timezone: Mapped[str] = mapped_column(String, default="UTC")
    # Local part of the inbound newsletter address: u.{token}@the configured domain.
    newsletter_token: Mapped[str | None] = mapped_column(String, unique=True, nullable=True)
    # Set when the user proves they own the address (#175).
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Hosted fetch budget exhausted (#169): scheduled polls for feeds only
    # this account follows wait until then.
    fetch_paused_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Keep this account's reading out of the crowd counts behind
    # collaborative warmup for other users (#210).
    collaborative_opt_out: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    # Win-back stage reached since the last opened digest (#238): 0 = none.
    reengagement_stage: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    reengagement_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Weekly "What I learned about you" email (#184): opt-in, off by default.
    weekly_email: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    weekly_email_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Hosted billing (#173). `tier` is what was bought; app.services.billing
    # .effective_plan() combines it with these dates.
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Trial emails sent so far (#235): 1 started, 2 ending soon, 3 ended.
    trial_email_stage: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Paused hosted account (#341): when the "will be deleted" reminder went out.
    deletion_reminder_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    plan_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    billing_provider: Mapped[str | None] = mapped_column(String, nullable=True)
    billing_customer_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    billing_subscription_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    billing_status: Mapped[str | None] = mapped_column(String, nullable=True)
    billing_portal_url: Mapped[str | None] = mapped_column(String, nullable=True)
    # Time of the newest provider event applied; older ones arriving late are ignored.
    billing_event_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Recorded consent on hosted signup (#181).
    terms_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    terms_version: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    @property
    def email_verified(self) -> bool:
        """True when verified, or when this instance doesn't require it."""
        from app.services.email_verification import is_verified

        return is_verified(self)

    @property
    def is_demo(self) -> bool:
        """True for the seeded demo persona on a demo instance (DEMO_MODE, #229)."""
        from app.config import get_settings

        settings = get_settings()
        return settings.demo_mode and self.email == settings.demo_user_email

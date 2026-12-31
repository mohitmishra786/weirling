from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, computed_field

from app.services.content_kind import kind_of


class ContentItemRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    source_id: uuid.UUID | None
    creator_platform_id: uuid.UUID | None
    url: str
    title: str
    author: str | None
    published_at: datetime | None
    fetched_at: datetime
    summary_headline: str | None
    summary_brief: str | None
    summary_detailed: str | None
    reading_time_minutes: int | None
    content_depth_score: float | None
    word_count: int | None
    has_citations: bool
    is_original_reporting: bool | None
    topic_clusters: list
    summarization_cached: bool
    # "llm" | "extractive" | None; the UI labels AI-written summaries (#177).
    summary_source: str | None = None
    # Set when the text (and so the summary) comes from the episode's own
    # published transcript (#252).
    transcript_url: str | None = None
    paywalled: bool = False
    page_type: str | None = None
    language: str | None = None
    lead_image_url: str | None = None
    origin: str = "followed"
    created_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def kind(self) -> str:
        """ "article", "video" or "paper", for the filters in the app."""
        return kind_of(self.url)


class ContentItemFullRead(ContentItemRead):
    """Includes extracted full_text — only returned by the single-item endpoint,
    not by feed/listing endpoints, to keep list responses light."""

    full_text: str | None
    # True when the text exists but this instance's display policy withholds
    # it (#177); the reader shows the summary and a link instead.
    full_text_withheld: bool = False


class UserContentInteractionCreate(BaseModel):
    digest_id: uuid.UUID | None = None
    content_item_id: uuid.UUID
    read_completion_pct: float | None = None
    time_on_page_seconds: int | None = None
    # Real reading telemetry (P0). When present these take precedence over the
    # legacy time-on-page heuristic in the reading_depth signal.
    scroll_depth_pct: float | None = None
    active_time_seconds: int | None = None
    reached_end: bool = False
    explicit_rating: int | None = None
    explicit_rating_reason: str | None = None
    saved: bool = False
    skipped: bool = False
    # The reader left for the original site (#157): records the open but
    # teaches nothing until they say how far they got.
    opened_externally: bool = False


class UserContentInteractionRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: uuid.UUID
    content_item_id: uuid.UUID
    prs_score: float | None
    was_suggested: bool
    surfaced_in_digest: bool
    read_completion_pct: float | None
    time_on_page_seconds: int | None
    explicit_rating: int | None
    explicit_rating_reason: str | None
    saved: bool
    skipped: bool
    created_at: datetime


class FeedItem(BaseModel):
    model_config = {"from_attributes": True}

    content: ContentItemRead
    prs_score: float | None
    signal_breakdown: dict

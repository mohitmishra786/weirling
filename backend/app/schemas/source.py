from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class SourceCreate(BaseModel):
    url: str
    priority: str = "normal"
    topics: list[str] = []


class SourceUpdate(BaseModel):
    priority: str | None = None
    trust_weight: float | None = None
    is_active: bool | None = None
    topics: list[str] | None = None


class SourceRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: uuid.UUID
    url: str
    name: str | None
    feed_url: str | None
    source_type: str
    trust_weight: float
    is_active: bool
    last_fetched_at: datetime | None
    latest_article_at: datetime | None = None
    next_poll_at: datetime | None = None
    last_error_at: datetime | None = None
    last_error: str | None = None
    fetch_error_count: int
    health: str  # healthy | degraded | failing | platform_outage | dead
    # Newsletter senders (#249): "direct" | "forwarded", and the sender's own
    # unsubscribe link/address ({"url": https or None, "mailto": ... or None}).
    newsletter_delivery: str | None = None
    unsubscribe_options: dict | None = None
    items_per_week: int = 0
    topics: list
    priority: str
    created_at: datetime

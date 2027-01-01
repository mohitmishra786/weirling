"""One daily spending limit for the instance's own AI keys.

`LLM_DAILY_BUDGET_USD` caps what all readers together can spend in a UTC day,
priced with `LLM_COST_PER_MILLION_TOKENS`. Past it the provider chain answers
None, so digests keep going out with extracts. Calls on a reader's own key
(#255) don't go through the chain and are neither counted nor stopped.

Calls already running when the limit is reached still finish, so the total can
pass it by a few calls.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime

from app.config import get_settings
from app.utils.logging import get_logger

logger = get_logger(__name__)

_metered: ContextVar[bool] = ContextVar("llm_metered", default=False)
_TTL_SECONDS = 2 * 86400


def _key() -> str:
    return f"llm:budget_tokens:{datetime.now(UTC):%Y%m%d}"


@contextmanager
def metered() -> Iterator[None]:
    """Count the tokens of the calls made inside against the budget."""
    token = _metered.set(True)
    try:
        yield
    finally:
        _metered.reset(token)


async def add(tokens: int) -> None:
    if tokens <= 0 or not _metered.get() or get_settings().llm_daily_budget_usd <= 0:
        return
    from app.utils.cache import cache_incr

    await cache_incr(_key(), tokens, ttl_seconds=_TTL_SECONDS)


async def exhausted() -> bool:
    """Whether today's budget is used up. True when the count can't be read:
    an extract is better than spending without a limit."""
    s = get_settings()
    if s.llm_daily_budget_usd <= 0:
        return False
    from app.utils.cache import cache_set_nx, get_redis

    try:
        tokens = int(await get_redis().get(_key()) or 0)
    except Exception as e:
        logger.warning("AI budget unreadable (%s); using extracts", type(e).__name__)
        return True
    if tokens / 1_000_000 * s.llm_cost_per_million_tokens < s.llm_daily_budget_usd:
        return False
    if await cache_set_nx(f"{_key()}:logged", 1, ttl_seconds=_TTL_SECONDS):
        logger.warning(
            "Daily AI budget of $%.2f reached; extracts until midnight UTC", s.llm_daily_budget_usd
        )
    return True

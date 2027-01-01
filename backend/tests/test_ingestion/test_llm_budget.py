"""The daily spending limit on the instance's own AI keys."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.config import Settings, get_settings, validate_settings
from app.services.llm import budget
from app.services.llm.client import _record
from app.services.llm.providers import Link, ProviderChain
from app.utils.cache import get_redis


class _Provider:
    """Answers every call and reports 600,000 tokens for it, like a client."""

    api_key = "k"

    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, **_) -> str:
        self.calls += 1
        await _record(True, tokens=600_000)
        return "ok"

    async def complete_json(self, **_) -> dict:
        self.calls += 1
        await _record(True, tokens=600_000)
        return {"ok": True}


@pytest.fixture
def limited(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "llm_daily_budget_usd", 1.0)
    monkeypatch.setattr(s, "llm_cost_per_million_tokens", 1.0)
    key = f"test:budget:{uuid.uuid4().hex}"
    monkeypatch.setattr(budget, "_key", lambda: key)
    return key


@pytest.mark.asyncio
async def test_chain_stops_at_the_budget(limited):
    provider = _Provider()
    chain = ProviderChain([Link("llm", provider)])
    assert await chain.complete(model="m", messages=[]) == "ok"  # $0.60
    assert await chain.complete_json(model="m", system="s", user="u") == {"ok": True}  # $1.20
    assert await chain.complete(model="m", messages=[]) is None
    assert await chain.complete_json(model="m", system="s", user="u") is None
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_a_readers_own_key_is_neither_counted_nor_stopped(limited):
    provider = _Provider()
    for _ in range(3):
        assert await provider.complete() == "ok"  # called directly, as user_keys does
    assert await get_redis().get(limited) is None
    assert not await budget.exhausted()


@pytest.mark.asyncio
async def test_no_model_call_is_charged_once_the_budget_is_gone(limited, monkeypatch):
    from app.services.summarization import lazy, summarizer

    monkeypatch.setattr(type(get_settings()), "llm_configured", property(lambda _: True))
    llm = SimpleNamespace(summarize=AsyncMock(return_value=None))
    monkeypatch.setattr(summarizer, "get_llm_summarizer", lambda: llm)
    item = SimpleNamespace(
        id=1, title="t", full_text="word " * 60, summary_source="", language="en", transcript_url=""
    )
    assert await lazy.ensure_llm_summaries([item]) == 1
    await get_redis().set(limited, 1_000_000)
    assert await lazy.ensure_llm_summaries([item]) == 0
    assert await lazy.ensure_llm_summaries([item], summarizer=llm) == 1  # the reader's own key
    assert llm.summarize.await_count == 2


@pytest.mark.asyncio
async def test_unreadable_count_stops_spending(limited, monkeypatch):
    broken = SimpleNamespace(get=AsyncMock(side_effect=ConnectionError))
    monkeypatch.setattr("app.utils.cache.get_redis", lambda: broken)
    assert await budget.exhausted()


@pytest.mark.asyncio
async def test_no_budget_means_no_limit_and_no_redis(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_daily_budget_usd", 0.0)
    monkeypatch.setattr("app.utils.cache.get_redis", lambda: pytest.fail("Redis used"))
    assert not await budget.exhausted()


def test_budget_without_a_price_refuses_to_start():
    s = Settings(
        _env_file=None,
        app_env="production",
        secret_key="x" * 40,
        llm_daily_budget_usd=2,
        llm_cost_per_million_tokens=0,
    )
    with pytest.raises(RuntimeError, match="LLM_COST_PER_MILLION_TOKENS"):
        validate_settings(s)

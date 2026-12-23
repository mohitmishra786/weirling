"""Claude first, then the OpenAI-compatible endpoint, then extractive."""

from __future__ import annotations

import json
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from app.config import get_settings
from app.services.llm.anthropic_client import AnthropicClient
from app.services.llm.client import LLMClient
from app.services.llm.providers import Link, ProviderChain, instance_chain
from app.services.summarization.groq_client import LLMSummarizer

SUMMARY = {
    "headline": "Claude wrote this",
    "brief": "Two sentences. Here.",
    "detailed": "A paragraph.",
    "depth_score": 0.6,
    "is_original_reporting": False,
    "has_citations": True,
    "topic_clusters": ["databases"],
    "reading_time_minutes": 4,
}


class _Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


def _message(text: str, stop_reason: str = "end_turn"):
    return SimpleNamespace(
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text),
        ],
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=100, output_tokens=50),
    )


class _FakeSDK:
    """Stands in for AsyncAnthropic: `replies` are messages or exceptions."""

    def __init__(self, *replies) -> None:
        self.replies = list(replies)
        self.calls: list[dict] = []
        self.messages = self

    async def create(self, **params):
        self.calls.append(params)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def _status_error(cls, status: int, message: str = "error"):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    response = httpx.Response(status, request=request, json={"error": {"message": message}})
    return cls(message, response=response, body=None)


def _claude(sdk: _FakeSDK, clock: _Clock | None = None) -> AnthropicClient:
    return AnthropicClient(
        api_key="sk-test", sdk=sdk, clock=clock or _Clock(), tpm=1_000_000, rpm=1_000
    )


def _groq(handler, **kwargs) -> LLMClient:
    async def no_sleep(_: float) -> None:
        return None

    return LLMClient(
        api_key="groq-key",
        transport=httpx.MockTransport(handler),
        sleep=no_sleep,
        tpm=100_000,
        rpm=1_000,
        **kwargs,
    )


def _groq_ok(seen: list[str]):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content)["model"])
        reply = json.dumps({**SUMMARY, "headline": "Groq wrote this"})
        return httpx.Response(200, json={"choices": [{"message": {"content": reply}}]})

    return handler


@pytest.mark.asyncio
async def test_claude_answers_and_groq_is_not_called():
    sdk = _FakeSDK(_message(json.dumps(SUMMARY)))
    groq_models: list[str] = []
    chain = ProviderChain(
        [
            Link("claude", _claude(sdk), model="claude-haiku-5-5"),
            Link("llm", _groq(_groq_ok(groq_models))),
        ]
    )
    result = await LLMSummarizer(llm=chain).summarize("T", "Body")
    assert result is not None and result.headline == "Claude wrote this"
    assert groq_models == []
    sent = sdk.calls[0]
    assert sent["model"] == "claude-haiku-5-5"
    assert sent["output_config"] == {"effort": get_settings().anthropic_effort}
    # Claude 5.5 models reject a non-default temperature; no prefill either.
    assert "temperature" not in sent
    assert sent["messages"][-1]["role"] == "user"
    assert "JSON" in sent["system"]
    assert sent["max_tokens"] > 1024  # room for thinking


@pytest.mark.parametrize(
    "error",
    [
        _status_error(anthropic.RateLimitError, 429),
        _status_error(anthropic.BadRequestError, 400, "Your credit balance is too low"),
        _status_error(anthropic.AuthenticationError, 401),
        _status_error(anthropic.InternalServerError, 529, "Overloaded"),
    ],
)
@pytest.mark.asyncio
async def test_claude_failure_falls_back_to_groq_and_benches_claude(error):
    clock = _Clock()
    sdk = _FakeSDK(error)
    groq_models: list[str] = []
    claude = _claude(sdk, clock)
    chain = ProviderChain(
        [
            Link("claude", claude, model="claude-haiku-5-5"),
            Link("llm", _groq(_groq_ok(groq_models))),
        ]
    )
    first = await LLMSummarizer(llm=chain).summarize("T", "Body")
    assert first is not None and first.headline == "Groq wrote this"
    # Groq gets its own model id, not Claude's.
    assert groq_models == [get_settings().llm_model_fast]
    assert claude.benched

    # While benched, Claude isn't asked again.
    await LLMSummarizer(llm=chain).summarize("T", "Body")
    assert len(sdk.calls) == 1 and len(groq_models) == 2

    clock.t += 3601  # every bench is over by now
    sdk.replies.append(_message(json.dumps(SUMMARY)))
    again = await LLMSummarizer(llm=chain).summarize("T", "Body")
    assert again is not None and again.headline == "Claude wrote this"


@pytest.mark.asyncio
async def test_refusal_and_cut_off_answers_fall_back_without_benching():
    sdk = _FakeSDK(_message("", "refusal"), _message('{"headline": "Cut', "max_tokens"))
    groq_models: list[str] = []
    claude = _claude(sdk)
    chain = ProviderChain([Link("claude", claude), Link("llm", _groq(_groq_ok(groq_models)))])
    for _ in range(2):
        result = await LLMSummarizer(llm=chain).summarize("T", "Body")
        assert result is not None and result.headline == "Groq wrote this"
    assert not claude.benched and len(sdk.calls) == 2


@pytest.mark.asyncio
async def test_whole_chain_failing_returns_none_for_the_extractive_fallback():
    def groq_down(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={})

    chain = ProviderChain(
        [
            Link("claude", _claude(_FakeSDK(_status_error(anthropic.RateLimitError, 429)))),
            Link("llm", _groq(groq_down)),
        ]
    )
    assert await LLMSummarizer(llm=chain).summarize("T", "Body") is None


@pytest.mark.asyncio
async def test_groq_daily_cap_is_skipped_until_its_retry_after():
    calls = {"n": 0}
    clock = _Clock()

    def capped(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, headers={"retry-after": "900"}, json={})

    groq = _groq(capped, clock=clock)
    msg = [{"role": "user", "content": "hi"}]
    assert await groq.complete(model="m", messages=msg) is None
    assert await groq.complete(model="m", messages=msg) is None
    assert calls["n"] == 1 and groq.cooling_down
    clock.t += 901
    await groq.complete(model="m", messages=msg)
    assert calls["n"] == 2


def test_instance_chain_puts_claude_first_only_when_configured(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "xai_api_key", "")
    assert [link.name for link in instance_chain().links] == ["llm"]
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    chain = instance_chain()
    assert [link.name for link in chain.links] == ["claude", "llm"]
    assert chain.links[0].model == settings.anthropic_model
    assert settings.llm_configured


def test_xai_defaults_match_docs():
    """Model id and base URL are the ones named on docs.x.ai, not invented."""
    from app.config import Settings

    assert Settings.model_fields["xai_base_url"].default == "https://api.x.ai/v1"
    assert Settings.model_fields["xai_model"].default == "grok-4.7"
    assert "api.x.ai" in Settings.model_fields["byok_allowed_base_urls"].default


def test_instance_chain_inserts_xai_between_claude_and_llm(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    monkeypatch.setattr(settings, "xai_api_key", "xai-test")
    monkeypatch.setattr(settings, "xai_base_url", "https://api.x.ai/v1")
    monkeypatch.setattr(settings, "xai_model", "grok-4.7")
    chain = instance_chain()
    assert [link.name for link in chain.links] == ["claude", "xai", "llm"]
    xai = chain.links[1]
    assert xai.model == "grok-4.7"
    assert xai.client.base_url == "https://api.x.ai/v1"
    assert xai.client.api_key == "xai-test"
    assert settings.llm_configured

    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "llm_api_key", "")
    assert [link.name for link in instance_chain().links] == ["xai", "llm"]
    assert settings.llm_model_label == "grok-4.7"
    assert settings.llm_configured


def _xai(handler) -> LLMClient:
    async def no_sleep(_: float) -> None:
        return None

    return LLMClient(
        base_url="https://api.x.ai/v1",
        api_key="xai-test",
        transport=httpx.MockTransport(handler),
        sleep=no_sleep,
        tpm=100_000,
        rpm=1_000,
    )


@pytest.mark.asyncio
async def test_xai_posts_chat_completions_with_bearer_key_and_configured_model():
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["model"] = json.loads(request.content)["model"]
        return httpx.Response(200, json={"choices": [{"message": {"content": "from xai"}}]})

    text = await _xai(handler).complete(
        model="grok-4.7", messages=[{"role": "user", "content": "hi"}]
    )
    assert text == "from xai"
    assert seen == {
        "url": "https://api.x.ai/v1/chat/completions",
        "auth": "Bearer xai-test",
        "model": "grok-4.7",
    }


@pytest.mark.asyncio
async def test_xai_failure_falls_through_to_llm(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "anthropic_api_key", "")

    def xai_down(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={})

    groq_models: list[str] = []
    chain = ProviderChain(
        [
            Link("xai", _xai(xai_down), model="grok-4.7"),
            Link("llm", _groq(_groq_ok(groq_models))),
        ]
    )
    result = await LLMSummarizer(llm=chain).summarize("T", "Body")
    assert result is not None and result.headline == "Groq wrote this"
    assert groq_models == [settings.llm_model_fast]


def test_llm_order_puts_openai_between_claude_and_groq(monkeypatch):
    settings = get_settings()
    for name, value in {
        "anthropic_api_key": "sk-ant",
        "xai_api_key": "",
        "llm_api_key": "gsk",
        "openai_fallback_enabled": True,
        "openai_api_key": "sk-openai",
        "openai_model": "gpt-6-luna",
    }.items():
        monkeypatch.setattr(settings, name, value)
    assert [link.name for link in instance_chain().links] == ["claude", "llm", "openai"]

    monkeypatch.setattr(settings, "llm_order", "claude, openai, nonsense, llm")
    chain = instance_chain()
    assert [link.name for link in chain.links] == ["claude", "openai", "llm"]
    assert chain.links[1].model == "gpt-6-luna"
    assert chain.links[1].client.base_url == "https://api.openai.com/v1"
    assert settings.llm_model_label == settings.anthropic_model

    monkeypatch.setattr(settings, "anthropic_api_key", "")
    assert settings.llm_model_label == "gpt-6-luna"
    monkeypatch.setattr(settings, "openai_fallback_enabled", False)
    assert [link.name for link in instance_chain().links] == ["llm"]


@pytest.mark.asyncio
async def test_openai_reasoning_models_get_the_parameters_they_accept():
    sent = []

    def ok(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})

    for base in ("https://api.openai.com/v1", "https://api.groq.com/openai/v1"):
        client = LLMClient(base_url=base, api_key="k", transport=httpx.MockTransport(ok))
        for model in ("gpt-6-luna", "gpt-4o-mini"):
            await client.complete(
                model=model, messages=[{"role": "user", "content": "hi"}], max_tokens=100
            )
    luna, *others = sent
    assert luna["max_completion_tokens"] > 100 and luna["reasoning_effort"] == "low"
    assert "temperature" not in luna and "max_tokens" not in luna
    for payload in others:
        assert payload["max_tokens"] == 100 and "temperature" in payload


@pytest.mark.asyncio
async def test_an_openai_account_without_credit_is_paused_not_retried():
    calls = {"n": 0}
    clock = _Clock()

    def no_credit(_: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, json={"error": {"code": "insufficient_quota"}})

    client = _groq(no_credit, clock=clock)
    msg = [{"role": "user", "content": "hi"}]
    assert await client.complete(model="m", messages=msg) is None
    assert await client.complete(model="m", messages=msg) is None
    assert calls["n"] == 1 and client.cooling_down
    clock.t += 1801
    assert not client.cooling_down


@pytest.mark.asyncio
async def test_an_empty_answer_goes_to_the_next_provider():
    def reply(text: str):
        return lambda _: httpx.Response(200, json={"choices": [{"message": {"content": text}}]})

    chain = ProviderChain([Link("openai", _groq(reply(""))), Link("llm", _groq(reply("hello")))])
    assert await chain.complete(model="m", messages=[{"role": "user", "content": "x"}]) == "hello"

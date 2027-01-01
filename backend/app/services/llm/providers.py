"""The instance's LLM providers, tried in order.

LLM_ORDER sets the order. By default Claude (ANTHROPIC_API_KEY) comes first,
then xAI Grok (XAI_API_KEY, not Groq), then the OpenAI-compatible LLM_*
endpoint (Groq by default) with its per-task models, then OpenAI. Only
providers with a key are asked. A provider that returns None, or is benched
or cooling down, is passed over; None from the whole chain means the caller
keeps its extractive fallback.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from app.config import get_settings
from app.services.llm import budget
from app.utils.logging import get_logger

logger = get_logger(__name__)


class Provider(Protocol):
    @property
    def api_key(self) -> str:
        """The key in use; empty when the provider isn't configured."""

    async def complete(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        max_tokens: int = 1024,
        temperature: float = 0.1,
        json_mode: bool = False,
    ) -> str | None:
        """The reply text, or None when the provider can't answer."""

    async def complete_json(
        self, *, model: str, system: str, user: str, max_tokens: int = 1024
    ) -> dict[str, Any] | None:
        """A JSON object from the reply, or None."""


@dataclass
class Link:
    name: str
    client: Provider
    # Replaces the caller's model id, which names an LLM_* model.
    model: str | None = None


class ProviderChain:
    def __init__(self, links: list[Link]) -> None:
        self.links = links

    @property
    def api_key(self) -> str:
        return next((link.client.api_key for link in self.links if link.client.api_key), "")

    async def complete(self, *, model: str, **kwargs: Any) -> str | None:
        if await budget.exhausted():
            return None
        for i, link in enumerate(self.links):
            with budget.metered():
                text = await link.client.complete(model=link.model or model, **kwargs)
            if text is not None:
                if i:
                    logger.info("LLM call answered by fallback %s", link.name)
                return text
        return None

    async def complete_json(self, *, model: str, **kwargs: Any) -> dict[str, Any] | None:
        if await budget.exhausted():
            return None
        for i, link in enumerate(self.links):
            with budget.metered():
                data = await link.client.complete_json(model=link.model or model, **kwargs)
            if data is not None:
                if i:
                    logger.info("LLM call answered by fallback %s", link.name)
                return data
        return None


# Paid OpenAI accounts allow far more; this only smooths a burst.
_OPENAI_TPM = 200_000
_OPENAI_RPM = 60


def instance_chain() -> ProviderChain:
    """The configured providers in LLM_ORDER. Build once per process so
    rate buckets, benches and cooldowns persist between calls."""
    from app.services.llm.anthropic_client import AnthropicClient
    from app.services.llm.client import LLMClient

    settings = get_settings()
    links: list[Link] = []
    for name in settings.llm_providers:
        if name == "claude" and settings.anthropic_api_key:
            links.append(Link(name, AnthropicClient(), model=settings.anthropic_model))
        elif name == "xai" and settings.xai_api_key:
            client = LLMClient(base_url=settings.xai_base_url, api_key=settings.xai_api_key)
            links.append(Link(name, client, model=settings.xai_model))
        elif name == "openai" and settings.openai_configured:
            client = LLMClient(
                base_url=settings.openai_base_url,
                api_key=settings.openai_api_key,
                tpm=_OPENAI_TPM,
                rpm=_OPENAI_RPM,
            )
            links.append(Link(name, client, model=settings.openai_model))
        elif name == "llm":
            links.append(Link(name, LLMClient()))
    return ProviderChain(links)

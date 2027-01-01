"""Every button that calls the instance's AI counts against the daily allowance."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.services import entitlements as ent


@pytest.mark.asyncio
async def test_onboarding_ai_calls_stop_at_the_allowance(
    client, test_user_data, monkeypatch, db_session
):
    monkeypatch.setattr(ent.settings, "deployment_mode", "hosted")
    monkeypatch.setattr(ent.settings, "billing_provider", "")
    monkeypatch.setattr(ent.settings, "hosted_plan_quotas", {"trial": {"llm_summaries_per_day": 2}})
    with patch("app.utils.email.send_email", new=AsyncMock()):
        token = (
            await client.post(
                "/api/v1/auth/register", json={**test_user_data, "accept_terms": True}
            )
        ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    expand = AsyncMock(return_value=["Query planners"])
    pick = AsyncMock(return_value=["ai-research"])
    with (
        patch("app.services.summarization.groq_client.LLMSummarizer.expand_interests", expand),
        patch("app.services.cold_start.pack_picker._ask_llm", pick),
        patch("app.services.cold_start.pack_picker.cache_get", AsyncMock(return_value=None)),
        patch("app.services.cold_start.pack_picker.cache_set", AsyncMock()),
    ):
        for _ in range(3):
            resp = await client.post(
                "/api/v1/onboarding/expand-interests",
                json={"interest_text": "databases and compilers"},
                headers=headers,
            )
            assert resp.status_code == 200 and resp.json()["topics"]
        packs = await client.get("/api/v1/sources/starter-packs?topics=databases", headers=headers)
        assert packs.status_code == 200
        assert any(p["suggested"] for p in packs.json())  # the built-in matching still works
    assert expand.await_count == 2
    pick.assert_not_awaited()

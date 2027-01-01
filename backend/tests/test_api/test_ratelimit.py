"""Auth rate-limiting + non-enumerating login (audit 06-4)."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from app.utils import ratelimit


@pytest.mark.asyncio
async def test_login_does_not_enumerate_accounts(client: AsyncClient, test_user_data: dict):
    """A wrong password and a non-existent account return the identical 401."""
    await client.post("/api/v1/auth/register", json=test_user_data)

    wrong_pw = await client.post(
        "/api/v1/auth/login",
        json={"email": test_user_data["email"], "password": "definitely-wrong"},
    )
    no_account = await client.post(
        "/api/v1/auth/login",
        json={"email": f"ghost_{uuid.uuid4().hex}@example.com", "password": "whatever"},
    )
    assert wrong_pw.status_code == no_account.status_code == 401
    assert wrong_pw.json()["detail"] == no_account.json()["detail"]


@pytest.mark.asyncio
async def test_register_is_rate_limited(client: AsyncClient, monkeypatch):
    """With a low register limit, the N+1th attempt from one IP is 429."""
    from app.api import auth
    from app.main import app

    # Re-enable limiting (autouse fixture disabled it) with a tiny window/limit,
    # substituting our limiter for the route's original dependency instance.
    limiter = ratelimit.RateLimiter(
        max_requests=3, window_seconds=60, scope=f"reg-{uuid.uuid4().hex}"
    )
    monkeypatch.setattr(ratelimit.settings, "rate_limit_enabled", True)
    app.dependency_overrides[auth.register_rate_limit] = limiter
    try:
        statuses = []
        for _ in range(5):
            resp = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": f"u_{uuid.uuid4().hex}@example.com",
                    "password": "TestPass123!",
                    "display_name": "U",
                },
            )
            statuses.append(resp.status_code)
    finally:
        app.dependency_overrides.pop(auth.register_rate_limit, None)

    assert 429 in statuses, statuses
    assert statuses[:3] == [201, 201, 201]


@pytest.mark.asyncio
async def test_a_faked_forwarded_address_does_not_reset_the_limit(client: AsyncClient, monkeypatch):
    """With CLIENT_IP_HEADER set, only the proxy's header picks the counter."""
    from app.api import auth
    from app.main import app

    limiter = ratelimit.RateLimiter(
        max_requests=2, window_seconds=60, scope=f"login-{uuid.uuid4().hex}"
    )
    monkeypatch.setattr(ratelimit.settings, "rate_limit_enabled", True)
    monkeypatch.setattr(ratelimit.settings, "client_ip_header", "CF-Connecting-IP")
    app.dependency_overrides[auth.login_rate_limit] = limiter

    async def attempt(n: int, real: str) -> int:
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "ghost@example.com", "password": "whatever"},
            headers={"X-Forwarded-For": f"203.0.113.{n}", "CF-Connecting-IP": real},
        )
        return resp.status_code

    try:
        assert [await attempt(n, "198.51.100.7") for n in range(4)] == [401, 401, 429, 429]
        assert await attempt(9, "198.51.100.8") == 401  # someone else is unaffected
        # One IPv6 connection can use any address in its /64.
        assert [await attempt(n, f"2001:db8:0:1::{n + 1}") for n in range(3)] == [401, 401, 429]
        assert await attempt(9, "2001:db8:0:2::1") == 401
    finally:
        app.dependency_overrides.pop(auth.login_rate_limit, None)


@pytest.mark.asyncio
async def test_signups_have_a_daily_limit_per_address(client: AsyncClient, monkeypatch):
    from app.api import auth
    from app.main import app

    monkeypatch.setattr(ratelimit.settings, "rate_limit_enabled", True)
    daily = ratelimit.RateLimiter(
        max_requests=1, window_seconds=86400, scope=f"day-{uuid.uuid4().hex}"
    )
    app.dependency_overrides[auth.register_rate_limit] = lambda: None
    app.dependency_overrides[auth.register_daily_limit] = daily
    try:
        statuses = [
            (
                await client.post(
                    "/api/v1/auth/register",
                    json={"email": f"d_{uuid.uuid4().hex}@example.com", "password": "TestPass123!"},
                )
            ).status_code
            for _ in range(2)
        ]
    finally:
        app.dependency_overrides.pop(auth.register_rate_limit, None)
        app.dependency_overrides.pop(auth.register_daily_limit, None)
    assert statuses == [201, 429]

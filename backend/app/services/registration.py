"""Who may create an account on this instance (#153).

`REGISTRATION_MODE`:
- `closed`: only the first account (the instance owner) can register;
- `invite`: new accounts need a code from `REGISTRATION_INVITE_CODES`
  (comma-separated); the first account never needs one;
- `open`: anyone can register, up to `HOSTED_MAX_ACCOUNTS` on hosted. Past
  that, an invite code still works.

Default: `closed` in selfhost mode (an exposed self-hosted instance must not
let strangers spend its fetch capacity and LLM key), `open` on hosted.
"""

from __future__ import annotations

import hmac
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.user import User

MODES = ("closed", "invite", "open")
FULL_MESSAGE = "All the places in this beta are taken for now."
# An unconfirmed sign-up holds its place this long, so made-up addresses
# can't keep the instance full.
UNCONFIRMED_HOLDS_PLACE = timedelta(days=7)


def effective_mode() -> str:
    s = get_settings()
    mode = (s.registration_mode or "").strip().lower()
    if mode in MODES:
        return mode
    return "open" if s.deployment_mode == "hosted" else "closed"


def _valid_invite(code: str | None) -> bool:
    if not code:
        return False
    codes = [c.strip() for c in get_settings().registration_invite_codes.split(",") if c.strip()]
    return any(hmac.compare_digest(code.strip(), valid) for valid in codes)


async def is_instance_owner(session: AsyncSession, user: User) -> bool:
    """The first account is the instance owner (#220, #234)."""
    first = (
        await session.execute(select(User.id).order_by(User.created_at, User.id).limit(1))
    ).scalar_one_or_none()
    return first == user.id


async def has_users(session: AsyncSession) -> bool:
    return bool((await session.execute(select(func.count(User.id)))).scalar())


async def is_full(session: AsyncSession) -> bool:
    """Hosted and at HOSTED_MAX_ACCOUNTS. Sign-ups at the same moment can pass
    the limit by one or two."""
    s = get_settings()
    if s.deployment_mode != "hosted" or s.hosted_max_accounts <= 0:
        return False
    holding = select(func.count(User.id)).where(
        or_(
            User.email_verified_at.is_not(None),
            User.created_at >= datetime.now(UTC) - UNCONFIRMED_HOLDS_PLACE,
        )
    )
    return ((await session.execute(holding)).scalar() or 0) >= s.hosted_max_accounts


async def can_register(session: AsyncSession, invite_code: str | None = None) -> tuple[bool, str]:
    """(allowed, reason-if-not)."""
    mode = effective_mode()
    if not await has_users(session):
        return True, ""
    if mode == "open":
        if _valid_invite(invite_code) or not await is_full(session):
            return True, ""
        return False, FULL_MESSAGE
    if mode == "invite":
        if _valid_invite(invite_code):
            return True, ""
        return False, "A valid invite code is required to create an account here."
    return False, "Registration is closed on this instance. Ask its owner for an account."

from __future__ import annotations

from datetime import UTC, datetime
from html import escape
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.content import ContentItem
from app.models.digest import Digest, DigestItem
from app.models.source import Source
from app.models.user import User
from app.services.content_kind import kind_of
from app.utils.email import send_email
from app.utils.logging import get_logger
from app.utils.signed_links import action_url
from app.utils.unsubscribe import unsubscribe_url

logger = get_logger(__name__)

TEMPLATES_DIR = Path(__file__).parent.parent.parent.parent / "templates"

# Papers take long to read, so an email carries only the best few. The digest
# in the app keeps them all.
EMAIL_MAX_PAPERS = 2

_jinja_env: Environment | None = None


def _get_jinja_env() -> Environment:
    global _jinja_env
    if _jinja_env is None:
        _jinja_env = Environment(
            loader=FileSystemLoader(str(TEMPLATES_DIR)),
            autoescape=select_autoescape(["html"]),
        )
    return _jinja_env


# Mirrors frontend/src/lib/signals.ts::SIGNAL_LABELS — keep the two in sync
# (audit 09-6). Used for the email digest's "why ranked" labels.
SIGNAL_LABELS = {
    "semantic": "matches your interests",
    "reading_depth": "matches your reading depth preference",
    "suggestion": "similar to content you've discovered",
    "explicit_feedback": "aligns with your ratings",
    "source_trust": "from a highly trusted source",
    "content_quality": "high quality content",
    "temporal_context": "matches your current focus",
    "novelty": "expands your usual reading",
}


def _top_signals(breakdown: dict, n: int = 2) -> list[str]:
    """Use the web card's stored explanation. Never turn raw features into percentages."""
    contributions: dict[str, float] = breakdown.get("contributions") or {}
    neutral = set(breakdown.get("no_data") or [])
    ranked = sorted(
        (
            key
            for key, value in contributions.items()
            if key in SIGNAL_LABELS
            and key not in neutral
            and isinstance(value, int | float)
            and value > 0
        ),
        key=contributions.__getitem__,
        reverse=True,
    )
    if not ranked:
        return []
    explanation = breakdown.get("explanation") or breakdown.get("why_topics")
    if isinstance(explanation, str) and explanation.strip():
        return [explanation]
    return [SIGNAL_LABELS[key] for key in ranked[:n]]


def _limit_papers(items: list[DigestItem], content_map: dict) -> tuple[list[DigestItem], int]:
    """(items for the email, how many papers were left out).

    A digest made only of papers is sent whole: that reader follows nothing else.
    """
    papers = [
        item
        for item in items
        if (content := content_map.get(item.content_item_id)) and kind_of(content.url) == "paper"
    ]
    if len(papers) == len(items):
        return items, 0
    extra = {item.id for item in papers[EMAIL_MAX_PAPERS:]}
    return [item for item in items if item.id not in extra], len(extra)


async def _pending_dead_sources(user_id, session: AsyncSession) -> list[str]:
    result = await session.execute(
        select(Source).where(Source.user_id == user_id, Source.dead_notice_pending.is_(True))
    )
    return [source.name or source.url for source in result.scalars().all()]


async def _clear_dead_notices(user_id, session: AsyncSession) -> None:
    result = await session.execute(
        select(Source).where(Source.user_id == user_id, Source.dead_notice_pending.is_(True))
    )
    for source in result.scalars().all():
        source.dead_notice_pending = False


HTML_LIMIT = 90_000


def _render_edition(template, sections: dict, *, timed: bool, **context) -> tuple[str, dict, int]:
    """Size the escaped, linked output, dropping whole cards only after compacting."""
    from types import SimpleNamespace

    def clip(value, limit):
        return value[: limit - 1] + "…" if value and len(value) > limit else value

    rows = [(name, row) for name, group in sections.items() for row in group]
    count = min(3, len(rows)) if timed else len(rows)

    def render(n, compact):
        visible: dict[str, list] = {}
        for index, (name, row) in enumerate(rows[:n]):
            story = row["content"]
            short = index > 0 and (compact or timed)
            content = SimpleNamespace(
                title=clip(story.title, 240),
                author=clip(story.author, 80),
                reading_time_minutes=story.reading_time_minutes,
                summary_brief=clip(story.summary_brief, 110 if short else 480),
                summary_source=story.summary_source,
            )
            visible.setdefault(name, []).append(
                {
                    **row,
                    "content": content,
                    "compact": short,
                    "discovered_via": clip(row.get("discovered_via"), 120),
                    "why_ranked": [clip(value, 160) for value in row["why_ranked"][:1]],
                }
            )
        omitted = len(rows) - n
        html = template.render(
            **context,
            sections=visible,
            item_count=n,
            omitted=omitted,
            lead_title=clip(rows[0][1]["content"].title, 120) if n else None,
        )
        return html, visible, omitted

    full = render(count, False)
    if len(full[0].encode()) <= HTML_LIMIT:
        return full
    # Search on a prefix so no item moves ahead of another.
    lo, hi = 0, count
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        result = render(mid, True)
        if len(result[0].encode()) <= HTML_LIMIT:
            best, lo = result, mid + 1
        else:
            hi = mid - 1
    if best is None:
        raise ValueError("Digest footer alone exceeds email limit")
    return best


async def deliver_digest(digest: Digest, user: User, session: AsyncSession) -> bool:
    # Delivery is idempotent: a task retry (or a duplicate enqueue from the
    # build-recovery path) must not send a second email (CodeRabbit).
    if digest.delivered_at is not None:
        logger.info(f"Digest {digest.id} already delivered at {digest.delivered_at}; skipping")
        return True
    from app.services.email_verification import may_email

    if not may_email(user):
        # Readable in the app; no email until the address is confirmed (#175).
        logger.info(f"Digest {digest.id} not emailed: {user.id} has not verified their email")
        return False

    # Load digest items with content
    items_result = await session.execute(
        select(DigestItem).where(DigestItem.digest_id == digest.id).order_by(DigestItem.position)
    )
    digest_items = list(items_result.scalars().all())

    content_ids = [di.content_item_id for di in digest_items]
    content_result = await session.execute(
        select(ContentItem).where(ContentItem.id.in_(content_ids))
    )
    content_map = {c.id: c for c in content_result.scalars().all()}

    digest_items = [di for di in digest_items if di.content_item_id in content_map]
    digest_items, more_papers = _limit_papers(digest_items, content_map)

    # Group by section
    sections: dict[str, list[dict]] = {}
    for di in digest_items:
        content = content_map[di.content_item_id]
        section = di.section
        if section not in sections:
            sections[section] = []
        sections[section].append(
            {
                "content": content,
                "prs_score": di.prs_score,
                "signal_breakdown": di.signal_breakdown,
                "why_ranked": _top_signals(di.signal_breakdown or {}),
                "is_discovery": section == "discovery",
                # Where a discovery item came from, shown in its badge (#141, #217).
                "discovered_via": (di.signal_breakdown or {}).get("discovered_via")
                or getattr(content, "discovered_via", None),
                "position": di.position,
                # Signed one-click actions (UX-04): title click-through goes
                # through the instance so reading telemetry can follow.
                "open_url": action_url(user.id, content.id, "open", edition=digest.id),
                "up_url": action_url(user.id, content.id, "up", edition=digest.id),
                "down_url": action_url(user.id, content.id, "down", edition=digest.id),
                "save_url": action_url(user.id, content.id, "save", edition=digest.id),
            }
        )

    # Working preferences + unsubscribe links (audit 08-5); the old template
    # hard-coded http://localhost:3000, which is broken in production.
    settings = get_settings()
    preferences_url = f"{settings.frontend_url.rstrip('/')}/preferences"
    unsub_url = unsubscribe_url(user.id)
    digest_url = f"{settings.frontend_url.rstrip('/')}/digest?id={digest.id}"

    budget = (digest.coverage or {}).get("budget")
    notices = await _pending_dead_sources(user.id, session)
    sources_url = f"{settings.frontend_url.rstrip('/')}/sources"
    try:
        template = _get_jinja_env().get_template("digest_email.html")
        html_body, visible, omitted = _render_edition(
            template,
            sections,
            timed=bool(budget),
            user=user,
            digest=digest,
            more_papers=more_papers,
            digest_url=digest_url,
            generated_at=digest.generated_at.strftime("%B %d, %Y"),
            preferences_url=preferences_url,
            unsubscribe_url=unsub_url,
            physical_address=settings.email_physical_address,
            dead_sources=[name[:100] for name in notices[:10]],
            sources_url=sources_url,
            logo_url=f"{settings.frontend_url.rstrip('/')}/apple-touch-icon.png",
        )
    except Exception:
        logger.exception("Rendering failed, using minimal edition email")
        visible, omitted = {}, len(digest_items)
        html_body = (
            f'<p><a href="{escape(digest_url)}">Read the full edition</a></p>'
            f'<p><a href="{escape(sources_url)}">Check sources</a> · '
            f'<a href="{escape(preferences_url)}">Manage preferences</a> · '
            f'<a href="{escape(unsub_url)}">Unsubscribe</a></p>'
            f'<p>{escape(settings.email_physical_address or "")}</p>'
        )
        if len(html_body.encode()) > HTML_LIMIT:
            logger.error("Email footer configuration exceeds HTML limit")
            return False

    text_body = _build_text_body(user, visible, preferences_url, unsub_url)
    if more_papers:
        text_body += f"\n{_more_papers_line(more_papers)}"
    if omitted:
        text_body += f"\n{omitted} more in this edition"
    text_body += f"\nFull edition: {digest_url}\nCheck sources: {sources_url}\n{settings.email_physical_address or ''}"

    # RFC 8058 one-click unsubscribe + mailto fallback.
    extra_headers = {
        "List-Unsubscribe": f"<{unsub_url}>, <mailto:{settings.sender_email}?subject=unsubscribe>",
        "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
    }

    count = len(digest_items) + more_papers
    subject = f"Weirling · {count} {'pick' if count == 1 else 'picks'}"
    subject += f" for your {budget} minutes" if budget else digest.generated_at.strftime(" · %b %d")
    success = await send_email(
        to=user.email,
        subject=subject,
        html_body=html_body,
        text_body=text_body,
        extra_headers=extra_headers,
    )

    if success:
        digest.delivered_at = datetime.now(UTC)
        from app.services.product_metrics import track

        await track(session, user.id, "digest_sent", method="email")
        await _clear_dead_notices(user.id, session)
        await session.flush()

    return success


def _more_papers_line(count: int) -> str:
    return f"{count} more {'paper is' if count == 1 else 'papers are'} in your digest"


def _fallback_html(user: User, sections: dict) -> str:
    # Escape every interpolated value: titles/summaries/URLs come from ingested
    # third-party content and would otherwise inject HTML into the email (XSS,
    # audit 06-7). The Jinja template autoescapes; this hand-built fallback must
    # do so explicitly.
    parts = ["<h1>Your Weirling Digest</h1>"]
    for section_name, items in sections.items():
        parts.append(f"<h2>{escape(section_name.replace('_', ' ').title())}</h2>")
        for item_data in items:
            content = item_data["content"]
            parts.append(
                f'<div><h3><a href="{escape(content.url, quote=True)}">'
                f"{escape(content.title)}</a></h3>"
            )
            if content.summary_brief:
                label = (
                    "<small>AI summary:</small> "
                    if getattr(content, "summary_source", None) == "llm"
                    else ""
                )
                parts.append(f"<p>{label}{escape(content.summary_brief)}</p>")
            parts.append("</div>")
    return "".join(parts)


def _build_text_body(
    user: User, sections: dict, preferences_url: str = "", unsubscribe: str = ""
) -> str:
    lines = ["Your Weirling Digest\n", "=" * 40]
    for section_name, items in sections.items():
        lines.append(f"\n{section_name.upper().replace('_', ' ')}\n" + "-" * 30)
        for item_data in items:
            content = item_data["content"]
            lines.append(f"\n{content.title}")
            if content.summary_brief:
                label = "AI summary: " if getattr(content, "summary_source", None) == "llm" else ""
                lines.append(f"{label}{content.summary_brief}")
            lines.append(f"Read: {item_data['open_url']}")
            if item_data.get("compact"):
                continue
            lines.append(
                f"Rate: Useful {item_data['up_url']}  ·  Not for me {item_data['down_url']}  ·  "
                f"Save: {item_data['save_url']}"
            )
    lines.append("\n" + "-" * 40)
    if preferences_url:
        lines.append(f"Manage preferences: {preferences_url}")
    if unsubscribe:
        lines.append(f"Unsubscribe: {unsubscribe}")
    return "\n".join(lines)

"""Rewrite stored extractive summaries with the current summarizer.

Summaries are written once, when an article is fetched, so a better
summarizer only shows on new articles until this runs. AI summaries are left
alone. Safe to run again, and while the app is running.

    docker compose exec backend python scripts/refresh_summaries.py [--dry-run]
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, update

BATCH = 200


async def refresh(session, *, dry_run: bool = False) -> tuple[int, int]:
    """(rows looked at, rows changed). Commits after each batch."""
    from app.models.content import ContentItem
    from app.services.summarization.extractive import extractive_text

    seen = changed = 0
    last = None
    while True:
        query = (
            select(ContentItem)
            .where(ContentItem.summary_source == "extractive", ContentItem.full_text.is_not(None))
            .order_by(ContentItem.id)
            .limit(BATCH)
        )
        if last is not None:
            query = query.where(ContentItem.id > last)
        items = list((await session.execute(query)).scalars().all())
        if not items:
            return seen, changed
        last = items[-1].id
        for item in items:
            seen += 1
            brief, detailed = extractive_text(item.title, item.full_text)
            brief, detailed = brief or item.title, detailed or item.title
            if (brief, detailed) == (item.summary_brief, item.summary_detailed):
                continue
            changed += 1
            if not dry_run:
                # An AI summary may have been written since the read: keep it.
                await session.execute(
                    update(ContentItem)
                    .where(ContentItem.id == item.id, ContentItem.summary_source == "extractive")
                    .values(summary_brief=brief, summary_detailed=detailed)
                    .execution_options(synchronize_session=False)
                )
        if not dry_run:
            await session.commit()
        session.expunge_all()


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="count the changes, write nothing")
    args = parser.parse_args()

    from app.database import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        seen, changed = await refresh(session, dry_run=args.dry_run)
    print(
        f"{seen} extractive summaries checked, {changed} {'would change' if args.dry_run else 'rewritten'}"
    )


if __name__ == "__main__":
    asyncio.run(main())

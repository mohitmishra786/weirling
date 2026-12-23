"""Whether an item is an article, a video or a research paper, from its address.

The same patterns run in Python and in Postgres (`~*`), so they use only
syntax both understand.
"""

from __future__ import annotations

import re

VIDEO = r"^https?://([a-z0-9-]+\.)*(youtube\.com|youtu\.be|vimeo\.com)/"
# Journals that also publish news are matched on their paper addresses only:
# nature.com/articles/d41586-... is journalism, /articles/s41586-... a paper.
PAPER = (
    r"^https?://([a-z0-9-]+\.)*("
    r"(arxiv|biorxiv|medrxiv|chemrxiv|openreview|aclanthology|jmlr|eprint\.iacr|doi)\.org/"
    r"|(neurips|nips)\.cc/paper"
    r"|proceedings\.mlr\.press/"
    r"|vldb\.org/pvldb/"
    r"|usenix\.org/(conference|system/files)/"
    r"|(acm|pnas|science)\.org/doi/"
    r"|journals\.plos\.org/"
    r"|nature\.com/articles/s[0-9]"
    r"|cell\.com/[a-z0-9-]+/(fulltext|abstract|pdf)/"
    r"|ieeexplore\.ieee\.org/(abstract/)?document/"
    r"|link\.springer\.com/(article|chapter)/"
    r"|sciencedirect\.com/science/article/"
    r"|ssrn\.com/sol3/papers"
    r"|pubmed\.ncbi\.nlm\.nih\.gov/"
    r"|ncbi\.nlm\.nih\.gov/pmc/"
    r"|pmc\.ncbi\.nlm\.nih\.gov/"
    r")"
)

KINDS = ("article", "video", "paper")
_VIDEO = re.compile(VIDEO, re.I)
_PAPER = re.compile(PAPER, re.I)


def kind_of(url: str | None) -> str:
    if _VIDEO.match(url or ""):
        return "video"
    if _PAPER.match(url or ""):
        return "paper"
    return "article"


def kind_filter(kind: str):
    """The SQL condition for `ContentItem` rows of one kind."""
    from sqlalchemy import and_

    from app.models.content import ContentItem

    video = ContentItem.url.regexp_match(VIDEO, "i")
    paper = ContentItem.url.regexp_match(PAPER, "i")
    if kind == "video":
        return video
    if kind == "paper":
        return paper
    return and_(~video, ~paper)

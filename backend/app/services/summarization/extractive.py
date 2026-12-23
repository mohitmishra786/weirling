"""Extractive summary used whenever the LLM is missing, rate-limited, or broken.

The opening sentences, then up to five key points picked from the rest of the
article: sentences that use its most frequent words and the title's words,
spread out rather than repeating each other. No network, no model. The digest
can always ship one of these.
"""

from __future__ import annotations

import re

from app.services.summarization.groq_client import SummarizationResult
from app.services.summarization.readable import readable_blocks, sentences

_WORD = re.compile(r"[a-z0-9']+")


def _tokens(text: str) -> set[str]:
    return {tok for tok in _WORD.findall(text.lower()) if len(tok) > 2}


_STOP = frozenset(
    """a about above after again against all also am an and any are as at be because been before
    being below between both but by can could did do does doing down during each few for from
    further had has have having he her here hers him his how i if in into is it its itself just
    me more most my no nor not now of off on once only or other our ours out over own same she
    should so some such than that the their theirs them then there these they this those through
    to too under until up very was we were what when where which while who whom why will with
    would you your yours new one two get got like make made use used using way ways many much
    via says said say per may might must shall within without across among around every
    including include includes really still even thing things lot lots time year years today
    week day days people post posts blog article read here https http www com""".split()
    # HTML that leaks through feeds with escaped markup: never a topic (#159:
    # "noopener noreferrer" showed up as an emerging topic).
    + """href rel noopener noreferrer nofollow target blank src img alt div span class style
    amp nbsp quot html org net""".split()
)
# Tags and escaped tags, stripped before counting words.
_TAG = re.compile(r"</?[a-zA-Z][^>]*>|&lt;/?[a-zA-Z].*?&gt;", re.S)


_HTML_WORDS = frozenset("href rel noopener noreferrer nofollow target blank src img".split())


def is_junk_topic(topic: str) -> bool:
    """A topic made of leaked HTML ("rel noopener"), stored before #159's fix."""
    return any(word in _HTML_WORDS for word in topic.lower().split())


def keyword_topics(title: str, full_text: str, k: int = 3) -> list[str]:
    """Up to `k` topic phrases without an LLM (#147).

    Title words count triple; a body bigram seen at least twice beats single
    words. Deterministic, so the same article always gets the same topics.
    """
    from collections import Counter
    from itertools import pairwise

    def words(text: str) -> list[str]:
        return [
            w
            for w in _WORD.findall(text.lower())
            if len(w) > 2 and w not in _STOP and not w.isdigit()
        ]

    title_words = words(title)
    body_words = words(" ".join(_TAG.sub(" ", full_text or "").split()[:600]))
    singles: Counter[str] = Counter()
    for w in title_words:
        singles[w] += 3
    for w in body_words:
        singles[w] += 1
    bigrams: Counter[str] = Counter(f"{a} {b}" for a, b in pairwise(body_words) if a != b)
    for a, b in pairwise(title_words):
        bigrams[f"{a} {b}"] += 2
    topics: list[str] = []
    for phrase, count in bigrams.most_common():
        if count < 2 or len(topics) >= k:
            break
        topics.append(phrase)
    for word, _ in singles.most_common():
        if len(topics) >= k:
            break
        if not any(word in t.split() for t in topics):
            topics.append(word)
    return topics[:k]


_REAL_TAG = re.compile(r"</?[a-zA-Z][^>]*>", re.S)


def plain_text(text: str | None) -> str:
    """Feed text without tags or entities: summaries are shown as text, so
    markup would appear literally ("<p>Article URL: <a href=…").

    With real tags present, escaped brackets are literal text (`Vec&lt;String&gt;`
    in a code sample stays "Vec<String>"); only a feed with no real tags is
    treated as double-escaped markup."""
    import html

    raw = text or ""
    stripped = _REAL_TAG.sub(" ", raw) if _REAL_TAG.search(raw) else _TAG.sub(" ", raw)
    return " ".join(html.unescape(stripped).split())


# An opening that needs the sentence before it to make sense.
_DANGLING = re.compile(
    r"^(?:but|and|so|or|however|also|then|this|that|these|those|it|its|they|he|she|his|her|their|"
    r"therefore|thus|hence|namely|overall|additionally|moreover|furthermore|similarly|finally|"
    r"on the other hand|in parallel|in a sense|as a result|as with|covers|instead|otherwise|for example|for instance|in this (?:post|article|video)|"
    r"as (?:mentioned|you can see)|see|note|here|below|above)\b",
    re.I,
)
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
_LEAD_CHARS = 320
_MAX_POINTS = 5
_POINT_MIN, _POINT_MAX = 40, 260


def _is_prose(sentence: str) -> bool:
    if len(sentence) < (8 if _CJK.search(sentence) else 20):
        return False
    letters = sum(c.isalpha() or c.isspace() for c in sentence)
    return letters / len(sentence) >= 0.75  # code, tables and paths fall below


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def _key_points(title: str, rest: list[tuple[str, bool]], lead: str, count: int) -> list[str]:
    """Up to `count` sentences of `rest`, best first picked, in article order."""
    from collections import Counter

    def content_words(text: str) -> set[str]:
        return {t for t in _tokens(text) if t not in _STOP and not t.isdigit()}

    words = [content_words(text) for text, _ in rest]
    frequency = Counter(word for group in words for word in group)
    if not frequency:
        return []
    top = max(frequency.values())
    title_words = content_words(title)

    def score(i: int) -> float:
        text, is_bullet = rest[i]
        if not words[i] or not _POINT_MIN <= len(text) <= _POINT_MAX:
            return 0.0
        value = sum(frequency[w] / top for w in words[i]) / (len(words[i]) + 4)
        value += 0.6 * len(words[i] & title_words) / max(1, len(title_words))
        if _DANGLING.match(text):
            value *= 0.45
        if text.rstrip("\"'”’)").endswith("?"):
            value *= 0.4
        elif not is_bullet and not re.search(r"[.!?。！？…][\"'”’)]*$", text):
            value *= 0.3  # a caption or a stray heading
        if re.search(r"\b(?:I|my|we'll|I'll|I'm)\b", text):
            value *= 0.8
        return value * (1.15 if is_bullet else 1.0) * (1.1 - 0.2 * i / len(rest))

    scores = [score(i) for i in range(len(rest))]
    chosen: list[int] = []
    seen = [content_words(lead)]
    while len(chosen) < count:

        def gain(i: int) -> float:
            overlap = max(len(words[i] & s) / max(1, min(len(words[i]), len(s) or 1)) for s in seen)
            return scores[i] * (1 - overlap)

        best = max((i for i in range(len(rest)) if i not in chosen), key=gain, default=None)
        if best is None or gain(best) <= 0.02:
            break
        chosen.append(best)
        seen.append(words[best])
    return [rest[i][0] for i in sorted(chosen)]


def extractive_text(title: str, full_text: str | None) -> tuple[str, str]:
    """(brief, detailed). Brief is two or three plain sentences. Detailed is
    the same opening followed by "- " lines, one key point each."""
    blocks = readable_blocks(title, full_text)
    units = [
        (sentence, is_bullet)
        for text, is_bullet in blocks
        for sentence in ([text] if is_bullet else sentences(text))
        if _is_prose(sentence)
    ]
    if not units:
        joined = _clip(" ".join(text for text, _ in blocks), _LEAD_CHARS)
        return joined, joined
    # The opening is running text when there is any, not the first list item.
    start = next((i for i, (_, is_bullet) in enumerate(units) if not is_bullet), 0)
    lead_parts: list[str] = []
    end = start
    while end < len(units) and len(lead_parts) < 3:
        sentence, is_bullet = units[end]
        if lead_parts and (is_bullet or sum(map(len, lead_parts)) + len(sentence) > _LEAD_CHARS):
            break
        lead_parts.append(sentence)
        end += 1
    lead = _clip(" ".join(lead_parts), 420)
    rest = units[:start] + units[end:]
    # Short pieces get fewer points: the summary must stay shorter than the text.
    count = min(_MAX_POINTS, max(2, (len(rest) + 1) // 2))
    points = _key_points(title, rest, lead, count)
    if len(points) < 2:
        return lead, lead
    return lead, lead + "\n\n" + "\n".join(f"- {point}" for point in points)


def extractive_summary(title: str, full_text: str) -> SummarizationResult:
    brief, detailed = extractive_text(title, full_text)
    full_text = plain_text(full_text)
    words = len(full_text.split()) if full_text else len(title.split())
    reading_time = max(1, round(words / 230)) if words else 1
    headline = (title.strip() or brief or "Untitled")[:180]
    return SummarizationResult(
        headline=headline,
        brief=brief or headline,
        detailed=detailed or headline,
        depth_score=0.5,
        is_original_reporting=False,
        has_citations=False,
        topic_clusters=keyword_topics(title, full_text),
        reading_time_minutes=reading_time,
        summary_source="extractive",
    )

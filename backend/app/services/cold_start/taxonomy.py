"""Offline interest expansion from a curated topic taxonomy (#196).

Without an LLM key, onboarding used to split free text into keywords, so
'rust, postgres internals' became two chips. The taxonomy (built around the
starter packs) maps aliases to topics and each topic to related ones, so the
same text expands to a useful set without any network call.

Matching is per phrase (comma, semicolon, slash, newline or 'and'): an exact
phrase match beats a whole-word key in the phrase, which beats a single word,
and only the best matches for a phrase count, so one loose word cannot drag
in unrelated topics.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

TAXONOMY_PATH = Path(__file__).parent.parent.parent / "data" / "topic_taxonomy.json"
MAX_TOPICS = 80  # as many as the ranker compares (MAX_INTEREST_VECTORS)
# Curated expansion of a short text; the reader's own topics may be more.
MAX_EXPANDED = 15
_SPLIT = re.compile(r"[,;/\n]|\band\b|\b&\b", re.IGNORECASE)
_WORD = re.compile(r"[a-z0-9][a-z0-9+#.\-]*")


@lru_cache(maxsize=1)
def _topics() -> list[dict]:
    data = json.loads(TAXONOMY_PATH.read_text())
    out = []
    for topic in data["topics"]:
        keys = {topic["label"].lower(), *(alias.lower() for alias in topic.get("aliases", []))}
        out.append({**topic, "_keys": keys})
    return out


def known_labels() -> list[str]:
    """Every taxonomy topic name, in file order."""
    return [t["label"] for t in _topics()]


def _labels() -> dict[str, str]:
    return {t["label"].lower(): t["label"] for t in _topics()}


def _score(phrase: str, words: set[str], keys: set[str]) -> int:
    best = 0
    for key in keys:
        if phrase == key:
            return 3
        if " " in key and re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", phrase):
            best = max(best, 2)
        elif key in words:
            best = max(best, 2 if len(words) == 1 else 1)
    return best


def expand(text: str) -> list[str]:
    """Taxonomy topics for free text: direct matches first, then related ones."""
    direct: list[str] = []
    for raw in _SPLIT.split(text or ""):
        phrase = " ".join(raw.lower().split())
        if len(phrase) < 2:
            continue
        words = set(_WORD.findall(phrase))
        scored = [(_score(phrase, words, t["_keys"]), t) for t in _topics()]
        top = max((s for s, _ in scored), default=0)
        if top == 0:
            continue
        direct.extend(t["label"] for s, t in scored if s == top)

    labels = _labels()
    ordered: list[str] = []
    for label in direct:
        if label not in ordered:
            ordered.append(label)
    for label in list(ordered):
        topic = next(t for t in _topics() if t["label"] == label)
        for related in topic.get("related", []):
            name = labels.get(related.lower(), related)
            if name not in ordered:
                ordered.append(name)
    return ordered[:MAX_EXPANDED]


# --- Topics from the reader's own words -----------------------------------

MAX_TOPIC_WORDS = 4
_PHRASE_SPLIT = re.compile(
    r"[,;:\n()]|(?<=[a-z]{4})/(?=[a-z]{4})|[.!?](?=\s|$)|\s[-\u2013\u2014]\s|\band\b|\bor\b|\s&\s",
    re.IGNORECASE,
)
_SENTENCE_SPLIT = re.compile(r"[.!?\n](?=\s|$)")
_LEAD_IN = re.compile(
    r"(?:(?:also|so|but|then|mainly|mostly|especially|particularly|including|such as|like|"
    r"the|a|an|my|our|some|any|anything|everything|all|things|stuff|topics|about|on|in|of|with|to) "
    r"|(?:i|we)(?:['\u2019]m| am| are)? (?:\w+ly |also |very )*"
    r"(?:read|work|follow|like|love|care|enjoy|study|build|write|do|use|want|learn|focus|track|"
    r"interested)\w* "
    r"|(?:read|work|follow|interested|care|focus|learn)(?:ing|ed|s)? )",
    re.IGNORECASE,
)
_TRAILERS = (
    " closely",
    " mostly",
    " mainly",
    " etc",
    " too",
    " as well",
    " a lot",
    " in general",
    " stuff",
)
_NEGATED_LIST = re.compile(
    r"\b(?:not (?:really |very |that )?interested|(?:don['\u2019]?t|do not) (?:really )?"
    r"(?:care|want|like|read|follow)|no interest|nothing (?:on|about)|avoid|except)\b",
    re.IGNORECASE,
)
_NEGATED = re.compile(r"\b(?:not|no|never|without)\b", re.IGNORECASE)
_TURN = re.compile(r"\b(?:but|only|just)\b", re.IGNORECASE)
# A phrase holding one of these is a piece of a sentence, not a topic.
_SENTENCE_WORDS = frozenset(
    """i me we us you he she they it is are was were be been am do does did have has had will would
    can could should that this these those which who what when where why how because if than then
    want need think feel know get got make more most much very really wants needs""".split()
)


# Verbs that are no topic alone ("finding and exploiting bugs"), unlike in
# "reinforcement learning".
_LONE_VERBS = frozenset("finding learning reading using building making".split())


def _strong_labels(phrase: str) -> list[str]:
    """Curated topics a phrase names outright; one loose word is not enough."""
    words = set(_WORD.findall(phrase))
    scored = [(_score(phrase, words, t["_keys"]), t["label"]) for t in _topics()]
    top = max((s for s, _ in scored), default=0)
    return [label for s, label in scored if s == top] if top >= 2 else []


def _trim(phrase: str) -> str:
    phrase = " ".join(phrase.split()).strip(" .,'\"")
    # Whitespace is now one space. Move the boundaries instead of searching
    # every suffix for a run of whitespace or copying the whole phrase per trim.
    start, end = 0, len(phrase)
    while True:
        lead = _LEAD_IN.match(phrase, start, end)
        if lead:
            start = lead.end()
        for tail in _TRAILERS:
            pos = end - len(tail)
            if pos >= start and phrase[pos:end].lower() == tail:
                end = pos
                break
        else:
            if not lead:
                return phrase[start:end]


def _phrases(text: str) -> tuple[list[str], list[str]]:
    """The phrases a reader wants, and the ones they ruled out."""
    wanted: list[str] = []
    unwanted: list[str] = []
    for sentence in _SENTENCE_SPLIT.split(text or ""):
        ruled_out = False
        for raw in _PHRASE_SPLIT.split(sentence):
            # "not X but Y" changes direction inside one phrase.
            for part_index, part in enumerate(_TURN.split(raw)):
                if part_index:
                    ruled_out = False
                if _NEGATED_LIST.search(part):
                    ruled_out = True  # "not interested in A, B or C" covers the list
                target = unwanted if ruled_out or _NEGATED.search(part) else wanted
                phrase = _trim(part)
                if len(phrase) > 1:
                    target.append(phrase)
    return wanted, unwanted


def topics_from_text(text: str) -> list[str]:
    """Topics in a free text, in the reader's own words.

    Nothing is added: topics a reader did not write had to be removed by hand.
    A curated name replaces only a single known word ("postgres"). Related
    topics are offered separately, see `suggested_topics`.
    """
    wanted, _ = _phrases(text)
    own: list[str] = []
    by_label = _labels()
    for phrase in wanted:
        low = phrase.lower()
        words = low.split()
        if low in by_label:
            own.append(by_label[low])
        elif len(words) == 1:
            labels = _strong_labels(low)
            if phrase.isupper() and len(phrase) > 2:
                own.append(phrase)  # LLVM, ELF, JEPA: more precise than any group
            elif labels:
                own.append(labels[0])
            elif len(phrase) > 2 and low not in _SENTENCE_WORDS | _LONE_VERBS:
                own.append(phrase[0].upper() + phrase[1:])
        elif len(words) <= MAX_TOPIC_WORDS and not _SENTENCE_WORDS & set(words):
            own.append(phrase[0].upper() + phrase[1:])
        else:
            # Part of a sentence ("how compilers optimise code"): what it names.
            own.extend(topics_in_title(phrase))
    return list({topic.lower(): topic for topic in reversed(own)}.values())[::-1][:MAX_TOPICS]


def suggested_topics(
    text: str, topics: list[str], extra: list[str] | None = None, limit: int = 8
) -> list[str]:
    """Related topics to offer, never to add: `extra` (a model's ideas) first,
    then curated neighbours. Leaves out what the reader has or ruled out."""
    _, unwanted = _phrases(text)
    skip = {t.lower() for t in topics}
    ruled_out = {label for phrase in unwanted for label in _strong_labels_anywhere(phrase)}
    named = [label for topic in topics for label in _strong_labels(topic.lower())]
    related = {t["label"]: t.get("related", []) for t in _topics()}
    out: list[str] = []
    neighbours = [n for name in named for n in related[name]]
    for label in [*(extra or []), *named, *neighbours]:
        # "postgres" is ruled out by "not PostgreSQL" too.
        if label.lower() not in skip and not ruled_out & {label, *_strong_labels(label.lower())}:
            skip.add(label.lower())
            out.append(label)
    return out[:limit]


def _strong_labels_anywhere(phrase: str) -> list[str]:
    """Curated topics mentioned anywhere in a longer phrase, single words included."""
    low = phrase.lower()
    words = set(_WORD.findall(low))
    return [t["label"] for t in _topics() if _score(low, words, t["_keys"]) >= 1]


# Single words that name a topic only on their own, not inside a headline.
_AMBIGUOUS = frozenset(
    """types systems scheduling evaluation inference agents alignment retrieval embeddings
    security hardware backend threads async shell parsing search science space statistics go
    caches chips benchmarks consistency kernel os pl fp privacy design startups git""".split()
)


def topics_in_title(title: str, limit: int = 3) -> list[str]:
    """Curated topics an article title names. Used in place of word pairs cut
    from the title ("engineers need"), which are not interests."""
    low = " ".join((title or "").lower().split())
    words = {word.rstrip(".-/") for word in _WORD.findall(low)}
    found = []
    for topic in _topics():
        hit = any(
            re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", low)
            if " " in key
            else key in words and key not in _AMBIGUOUS
            for key in topic["_keys"]
        )
        if hit:
            found.append(topic["label"])
    return found[:limit]


def interest_topics(item) -> list[str]:
    """The topics of an article that may become a reader's interests.

    A model's topics are used as they are. Without a model the stored ones are
    frequent word pairs, good enough to tell stories apart but not to describe
    a person, so only curated topics named in the title count.
    """
    if getattr(item, "summary_source", None) == "extractive":
        return topics_in_title(getattr(item, "title", "") or "")
    return list(getattr(item, "topic_clusters", None) or [])


def packs_for_topics(topics: list[str]) -> list[str]:
    """Starter-pack ids for confirmed topics, best match first (#152).

    A topic counts for its pack when it is a taxonomy label or expands to
    taxonomy topics; packs are ranked by how many topics point at them.
    """
    by_label = {t["label"].lower(): t["pack"] for t in _topics()}
    votes: dict[str, int] = {}
    for topic in topics:
        label = topic.strip().lower()
        packs = (
            [by_label[label]]
            if label in by_label
            else [by_label[m.lower()] for m in _strong_labels(label) if m.lower() in by_label]
        )
        for pack in packs:
            votes[pack] = votes.get(pack, 0) + 1
    return [pack for pack, _ in sorted(votes.items(), key=lambda kv: (-kv[1], kv[0]))]

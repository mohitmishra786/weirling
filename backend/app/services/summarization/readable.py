"""Turn an article body into clean blocks of prose, for summaries.

Feeds mix prose with things that are not prose: separator lines, bare links,
video timestamps, code, "subscribe to my channel". A summary built from the
raw text repeats them, so they are removed before any sentence is picked.
"""

from __future__ import annotations

import html
import re

_REAL_TAG = re.compile(r"</?[a-zA-Z][^>]*>", re.S)
_ESCAPED_TAG = re.compile(r"&lt;(/?[a-zA-Z].*?)&gt;", re.S)
# Whole elements whose text is not prose.
_DROP_ELEMENT = re.compile(
    r"<(script|style|pre|table|figure|figcaption|svg|nav|form|button|iframe|noscript|math|template)"
    r"\b[^>]*>.*?</\1\s*>",
    re.S | re.I,
)
_HEADING = re.compile(r"<h[1-6]\b[^>]*>.*?</h[1-6]\s*>", re.S | re.I)
# "Sponsored" sections in newsletters, up to the next heading or rule.
_SPONSORED = re.compile(
    r"<h[1-6]\b[^>]*>(?:(?!</h[1-6]).){0,200}?\bsponsor(?:(?!</h[1-6]).){0,200}</h[1-6]\s*>"
    r".{0,4000}?(?=<h[1-6]\b|<hr\b)",
    re.S | re.I,
)
_BLOCK_EDGE = re.compile(
    r"</?(?:p|div|li|ul|ol|blockquote|section|article|header|footer|aside|main|dl|dt|dd|tr|td|hr)"
    r"\b[^>]*>|<br\s*/?>",
    re.I,
)
_INVISIBLE = re.compile("[\u200b-\u200f\u2028-\u202e\u2060\ufeff\u00ad]")
_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
# Bounded: an open-ended name rescans long text without spaces (Chinese).
_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+")
_BULLET = re.compile(r"^\s*(?:[-*•‣▪●\u2013]|\d{1,2}[.)])\s+")
_TIMESTAMP = re.compile(r"^\W*\d{1,2}:\d{2}(?::\d{2})?\b")
_HANDLE = re.compile(r"(?:^|\s)[@#]\w[\w.-]*")
# Calls to action, not topics: "clients subscribe to topics" is prose.
_PROMO = re.compile(
    r"^\W*(?:please |don't forget to |like,? (?:and |& )?)?subscribe\b|"
    r"\bsubscribe (?:to (?:my|our|the) (?:channel|newsletter|podcast)|for (?:more|free)|here|now|today)\b|"
    r"\b(?:sponsored by|our sponsors?|today's sponsor|patreon|promo code|discount code|"
    r"like,? (?:and )?comment|join (?:this channel|our (?:discord|community|newsletter)|"
    r"my (?:discord|community|newsletter)|the (?:discord|community))|"
    r"follow (?:me|us) (?:on|at|for|here)|sign up (?:for|here|now|today)|start (?:a|your) free trial|"
    r"get access to perks|support (?:my work|the channel|this (?:channel|podcast|work|blog)|the show)|"
    r"affiliate links?|all rights reserved|appeared first on|continue reading|read more|music by|"
    r"check out (?:my|our)|click here|share this|leave a comment|view comments|article url|"
    r"comments url|table of contents|buy me a coffee|streamed & edited)\b|"
    r"\bfollow me\W*$|\bsponsors?:|\((?:ad|ads|sponsored|affiliate)\)",
    re.I,
)
_LABEL_ONLY = re.compile(r"^[\w /&'-]{1,40}:$")
_TERMINAL = re.compile(r"[.!?。！？…:;][\"'”’)\]]*$")
# Long promotional paragraphs exist, but a long paragraph that mentions a
# sponsor once is usually prose, so only short lines are judged by wording.
_PROMO_LINE_MAX = 220


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def _clean_line(line: str, title_key: str) -> str:
    """The line's prose, or "" when it has none."""
    line = " ".join(line.split())
    if not line or not re.search(r"\w", line) or _TIMESTAMP.match(line):
        return ""
    had_link = bool(_URL.search(line) or _EMAIL.search(line))
    # A link inside a sentence keeps its site name ("the class at ost2.fyi");
    # one after a colon, in brackets or at the end just goes.
    line = re.sub(r"[(\[]\s*(?:https?://|www\.)[^\s)\]]+\s*[)\]]", "", line, flags=re.I)
    line = re.sub(
        r"(?<=[a-z] )(?:https?://)?(?:www\.)?([\w-]+(?:\.[\w-]+)+)(?:/\S*?)?(?=[.,;!?]*(?:\s+\w|$))",
        lambda m: m.group(1) if "://" in m.group(0) or "www." in m.group(0) else m.group(0),
        line,
    )
    line = " ".join(_EMAIL.sub("", _URL.sub("", line)).split())
    if had_link:
        line = re.sub(r"\s+([.,;:!?)])", r"\1", line).replace("()", "").strip()
        # "Project page:" with its link gone says nothing; the text before stays.
        line = re.sub(r"(?:^|(?<=[.!?]))\s*[^.!?]{0,60}:$", "", line).strip()
    line = re.sub(r"\*{1,2}([^*]+)\*{1,2}", r"\1", line)
    line = re.sub(r"^abstract\s*[:.]\s*", "", line, flags=re.I).strip("|~=_ ").strip()
    words = re.findall(r"\w+", line)
    if not words or (had_link and len(words) < 6):
        return ""
    if len(line) <= _PROMO_LINE_MAX and _PROMO.search(line):
        return ""
    if len(_HANDLE.findall(line)) * 2 >= len(words):
        return ""
    if title_key and _norm(line) == title_key:
        return ""
    return line


def readable_blocks(title: str, text: str | None) -> list[tuple[str, bool]]:
    """Paragraphs of prose in order, each with whether it was a list item."""
    raw = text or ""
    if not _REAL_TAG.search(raw):
        # Double-escaped markup: some feeds publish "&lt;p&gt;Hello&lt;/p&gt;".
        raw = _ESCAPED_TAG.sub(r"<\1>", raw)
    is_html = bool(_REAL_TAG.search(raw))
    if is_html:
        raw = _DROP_ELEMENT.sub("\n\n", _SPONSORED.sub("\n\n", raw))
        raw = _HEADING.sub("\n\n", raw)
        # Newlines inside HTML are only spaces; block tags are the real breaks.
        if _BLOCK_EDGE.search(raw):
            raw = raw.replace("\n", " ")
        raw = re.sub(r"<li\b[^>]*>", "\n\n- ", raw, flags=re.I)
        raw = _REAL_TAG.sub(" ", _BLOCK_EDGE.sub("\n\n", raw))
        # Removing inline tags leaves "word ." behind.
        raw = re.sub(r"[ \t]+([.,;:!?)])(?=\s|$)", r"\1", raw)
    raw = _INVISIBLE.sub("", html.unescape(raw)).replace("\r\n", "\n")

    title_key = _norm(title)
    blocks: list[tuple[str, bool]] = []
    open_block = False
    previous = ""
    in_fence = False
    after_promo = False
    for line in raw.split("\n"):
        if not is_html and line.lstrip().startswith("```"):
            in_fence = not in_fence
            open_block = False
            continue
        if in_fence:
            continue
        bullet = bool(_BULLET.match(line))
        if not line.strip():
            open_block = after_promo = False
            continue
        cleaned = _clean_line(_BULLET.sub("", line) if bullet else line, title_key)
        # "Our sponsors:" is followed by their names, one short line each.
        if not cleaned and _PROMO.search(line):
            after_promo = True
        elif after_promo and len(line) < 100:
            cleaned = ""
        else:
            after_promo = False
        if not cleaned or _LABEL_ONLY.match(cleaned):
            open_block = False
            continue
        # A hard-wrapped paragraph continues on the next line; a finished
        # sentence or a short heading does not.
        wrapped = open_block and len(previous) >= 50 and not _TERMINAL.search(previous)
        if wrapped and not bullet:
            text_so_far, was_bullet = blocks[-1]
            blocks[-1] = (f"{text_so_far} {cleaned}", was_bullet)
        else:
            blocks.append((cleaned, bullet))
        open_block = True
        previous = cleaned
    return blocks


_ABBREVIATION = re.compile(
    r"(?:\b(?:e\.g|i\.e|vs|etc|dr|mr|mrs|ms|prof|fig|figs|eq|sec|no|al|approx|cf|st|jr|inc|ltd)|"
    r"\b[A-Z])\.$",
    re.I,
)
# Closing quotes and brackets stay with the sentence they end.
_SPLIT = re.compile(
    r"(?<=[.!?…])\s+|(?<=[.!?…][\"'”’)\]])\s+|(?<=[.!?…][\"'”’)\]]{2})\s+|(?<=[。！？])"
)


def sentences(block: str) -> list[str]:
    out: list[str] = []
    for part in _SPLIT.split(block):
        part = part.strip()
        if not part:
            continue
        # "e.g. this" and "version 2. something" are not sentence ends.
        if out and (_ABBREVIATION.search(out[-1]) or part[0].islower()):
            out[-1] = f"{out[-1]} {part}"
        else:
            out.append(part)
    return out

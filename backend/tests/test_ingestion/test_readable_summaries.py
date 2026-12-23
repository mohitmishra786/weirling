"""Extractive summaries hold prose only, as an opening plus key points."""

from __future__ import annotations

from app.services.summarization.extractive import extractive_summary, extractive_text
from app.services.summarization.groq_client import _parse_result_data
from app.services.summarization.readable import readable_blocks, sentences

VIDEO = """https://cppcon.org​
---

Back to Basics: Code Analysis - Alexsandro Thomas - CppCon 2026
---

In the C++ ecosystem, bugs found late are the most expensive ones to fix. Static analysis \
reads the code without running it and reports likely bugs. Dynamic analysis runs the program \
and watches what it does.

Sanitizers catch memory errors that code analysis alone cannot see. Compiler warnings are the \
cheapest form of code analysis and are often ignored.

LEARN ON OUR SITE (ad)
Join this channel to get access to perks:
https://www.youtube.com/channel/abc/join

Follow me 👉 https://twitter.com/someone
00:00 Intro
01:20 Warnings
"""


def test_a_video_description_loses_links_separators_and_promotion():
    brief, detailed = extractive_text(
        "Back to Basics: Code Analysis - Alexsandro Thomas - CppCon 2026", VIDEO
    )
    assert brief.startswith("In the C++ ecosystem, bugs found late")
    for junk in ("http", "---", "Join this", "LEARN ON", "Follow me", "00:00", "Alexsandro"):
        assert junk not in detailed
    opening, points = detailed.split("\n\n")
    assert opening == brief
    lines = points.split("\n")
    assert len(lines) == 2 and all(line.startswith("- ") for line in lines)
    assert "Sanitizers catch memory errors" in points


def test_html_drops_code_headings_and_sponsored_sections():
    body = (
        "<h2>Agents in the cloud (Sponsored)</h2><p>Build faster with our product today.</p>"
        "<h2>How it works</h2><p>The linker resolves symbols <a href='x'>lazily</a>.</p>"
        "<pre>int main() { return 0; }</pre><ul><li>Each call goes through the PLT.</li></ul>"
    )
    assert readable_blocks("Lazy binding", body) == [
        ("The linker resolves symbols lazily.", False),
        ("Each call goes through the PLT.", True),
    ]


def test_hard_wrapped_lines_are_one_paragraph():
    wrapped = (
        "We introduce a compact representation for robot manipulation that\n"
        "suppresses irrelevant variation. It needs no reconstruction."
    )
    assert len(readable_blocks("t", wrapped)) == 1


def test_sentences_keep_abbreviations_and_closing_quotes():
    assert sentences('Use a tool, e.g. perf. He said "stop." Then it ran.') == [
        "Use a tool, e.g. perf.",
        'He said "stop."',
        "Then it ran.",
    ]


def test_text_without_prose_falls_back_to_the_title():
    result = extractive_summary("Only links here", "https://example.com/a\n---\n00:10 Intro")
    assert result.brief == result.detailed == "Only links here"


def test_languages_without_spaces_still_get_a_summary():
    brief, _ = extractive_text("题目", "编译器把循环转换为更快的代码。链接器随后解析符号。")
    assert brief.startswith("编译器")


def test_a_model_answering_with_a_list_becomes_bullet_lines():
    result = _parse_result_data({"headline": "h", "brief": "b", "detailed": ["One", "- Two", ""]})
    assert result is not None and result.detailed == "- One\n- Two"


def test_a_trailing_link_does_not_drop_its_paragraph():
    text = "The hands meet the reference contacts in most frames. Project page: https://example.com/kit"
    assert (
        extractive_text("KIT", text)[0] == "The hands meet the reference contacts in most frames."
    )


def test_technical_prose_that_sounds_like_promotion_is_kept():
    for text in (
        "Clients subscribe to topics before the broker starts sending messages.",
        "The runtime does not support the new instruction set.",
    ):
        assert extractive_text("Title", text)[0] == text


def test_long_text_without_spaces_is_fast():
    import time

    started = time.perf_counter()
    extractive_text("t", "编译器把循环转换为更快的代码链接器随后解析符号" * 1300)
    assert time.perf_counter() - started < 1

"""Interest text becomes the reader's own topics, not loosely related ones."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services.cold_start.taxonomy import (
    _trim,
    interest_topics,
    suggested_topics,
    topics_from_text,
    topics_in_title,
)


def test_specific_phrases_are_kept_as_written():
    topics = topics_from_text("GPU architecture, robot learning, binary analysis")
    assert topics[:3] == ["GPU architecture", "Robot learning", "Binary analysis"]
    assert "MLOps" not in topics
    assert "Software architecture" not in topics


def test_sentences_give_topics_without_the_words_around_them():
    topics = topics_from_text(
        "I read about compilers, linkers and ELF. I also follow consensus algorithms closely. "
        "I work on memory allocators."
    )
    assert {"Compilers", "Linkers and loaders", "ELF"} <= set(topics)
    assert {"Consensus algorithms", "Memory allocators"} <= set(topics)
    assert not any(t.lower().startswith(("i ", "also", "work", "read")) for t in topics)


@pytest.mark.parametrize(
    "text",
    [
        "Compilers and databases. Not interested in crypto, startups or web development.",
        "Compilers, databases. I don't care about crypto or startups.",
        "Compilers and databases, no crypto",
    ],
)
def test_what_the_reader_rules_out_is_not_a_topic(text):
    topics = [t.lower() for t in topics_from_text(text)]
    assert "compilers" in topics
    assert not any(word in t for t in topics for word in ("crypto", "startup", "web dev"))


def test_a_long_list_is_kept_whole():
    names = [f"Subject number{i}" for i in range(20)]
    assert topics_from_text(", ".join(names)) == names


def test_related_topics_are_suggested_not_added():
    assert topics_from_text("rust") == ["Rust"]
    offered = suggested_topics("rust", ["Rust"])
    assert offered and "Rust" not in offered


def test_suggestions_leave_out_what_the_reader_ruled_out():
    text = "Compilers. Not interested in crypto."
    offered = suggested_topics(text, ["Compilers"], extra=["LLVM", "compilers"])
    assert "LLVM" in offered
    text = "Compilers. Not interested in PostgreSQL."
    assert "postgres" not in suggested_topics(text, ["Compilers"], extra=["postgres"])
    assert "compilers" not in offered


def test_titles_yield_curated_topics_only():
    assert topics_in_title("How the Linux kernel schedules threads") == [
        "Operating systems",
        "Linux",
    ]
    assert topics_in_title("Engineers need to keep in touch with Angie Jones") == []


def test_only_model_topics_become_interests_directly():
    item = SimpleNamespace(
        title="Angie Jones on building agents",
        topic_clusters=["angie jones", "building agents"],
        summary_source="extractive",
    )
    assert interest_topics(item) == []
    item.summary_source = "llm"
    assert interest_topics(item) == ["angie jones", "building agents"]


def test_descriptions_give_the_topics_they_name():
    topics = topics_from_text("How databases store data on disk, how compilers optimise code")
    assert "Compilers" in topics
    assert topics_from_text("I want to learn about consensus")[0] == "Consensus algorithms"
    assert "Web performance" not in topics_from_text("performance")


def test_learning_is_part_of_a_topic_but_not_one_alone():
    assert topics_from_text("Reinforcement learning, Rust") == ["Reinforcement learning", "Rust"]
    assert "Finding" not in topics_from_text("finding and exploiting bugs")


def test_a_title_may_end_in_a_full_stop():
    assert topics_in_title("Rust.") == ["Rust"]


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("  I’m   especially interested in Rust  AS  WELL  ", "Rust"),
        ("We are very actively following binary analysis a lot too", "binary analysis"),
        ("learning about machine learning", "machine learning"),
        ("Closely related topics", "Closely related topics"),
        ("also " * 2000 + "Go" + " mostly" * 2000, "Go"),
        ("data" + " " * 20000 + "structures", "data structures"),
    ],
)
def test_trim_only_complete_topic_boundaries(phrase, expected):
    assert _trim(phrase) == expected

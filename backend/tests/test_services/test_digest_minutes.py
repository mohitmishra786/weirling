from types import SimpleNamespace

from app.services.digest.sections import SectionBuilder


def select(times, minutes=None, discovery=None):
    ranked = [
        (
            SimpleNamespace(
                id=i,
                reading_time_minutes=time,
                topic_clusters=[],
                creator_platform_id=None,
                origin="discovery" if i == discovery else "feed",
            ),
            1.0,
            {},
        )
        for i, time in enumerate(times)
    ]
    sections = SectionBuilder(12).build(ranked, minutes=minutes)
    return [item.id for section in sections.values() for item, _, _ in section.items]


def test_budget_skips_long_reads_and_keeps_looking():
    assert select([15, 6, 5, 4], 10) == [1, 3]
    assert select([15, 6, 5, 4]) == [0, 1, 2, 3]
    assert select([15, 6], 5) == []


def test_budget_counts_missing_estimates_and_prioritizes_lead_over_discovery():
    assert select([None, 0, 3], 10) == [0, 1]
    assert select([5, 4, 5], 10, discovery=0) == [1, 2]


def test_estimate_is_never_an_email_ranking_reason():
    from app.services.digest.delivery import _top_signals

    assert _top_signals({"contributions": {"semantic": 0.7}, "edition_minutes": 5}) == [
        "matches your interests"
    ]

import unittest
from datetime import date

from reader_study import FIELDS, summarize


class TestStudy(unittest.TestCase):
    def test_empty_sheet_still_reports_totals(self):
        counts = summarize([], date(2027, 1, 1))
        self.assertEqual(list(counts), ["total"])
        self.assertEqual(counts["total"]["invited"], 0)
        self.assertIsNone(counts["total"]["median_seconds_among_successes"])

    def test_new_invites_and_pending_windows(self):
        invited = dict.fromkeys(FIELDS, "")
        invited.update(code="a", channel="pack-1", invited="2026-01-01")
        starter = dict(
            invited,
            code="b",
            started="2026-01-02",
            useful_seconds="280",
            useful_return_day="9",
            would_buy="yes",
            paid="no",
            cadence="weekly",
        )
        recent = dict(invited, code="c", started="2026-01-19")
        counts = summarize([invited, starter, recent], date(2026, 1, 20))
        self.assertEqual(counts["channel/pack-1"]["invited"], 3)
        self.assertEqual(counts["total"]["started"], 2)
        self.assertEqual(counts["total"]["eligible_14d"], 1)
        self.assertEqual(counts["cadence/weekly"]["useful_return"], 1)
        self.assertEqual(counts["total"]["would_buy"], 1)
        self.assertEqual(counts["total"]["paid"], 0)
        with self.assertRaises(ValueError):
            summarize([invited, invited], date(2026, 1, 20))

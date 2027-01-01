import csv
import json
import tempfile
import unittest
from pathlib import Path

from blind_summaries import SOURCE, prepare


class BlindTest(unittest.TestCase):
    def test_balanced_pairs_and_no_model_names(self):
        rows = [json.loads(line) for line in SOURCE.read_text().splitlines()]
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "sheets"
            self.assertEqual(prepare(rows, out, seed=1), (41, 9))
            sheets = []
            for name in ("reviewer-1", "reviewer-2", "private-key"):
                with (out / f"{name}.csv").open() as f:
                    sheets.append({r["id"]: r for r in csv.DictReader(f)})
            a, b, key = sheets
            self.assertEqual(len(a), 41)
            self.assertLessEqual(
                abs(
                    sum(1 if v["reviewer_1_a"] == "fast" else -1 for v in key.values())
                ),
                1,
            )
            for row in rows:
                i = row["id"]
                if i in key:
                    self.assertEqual(a[i]["a_brief"], b[i]["b_brief"])
                    self.assertEqual(
                        b[i]["a_brief"], row[key[i]["reviewer_2_a"]]["brief"]
                    )
                    self.assertNotIn("fast", a[i])
                    self.assertNotIn("large", b[i])
                    self.assertFalse(a[i]["prefer"])

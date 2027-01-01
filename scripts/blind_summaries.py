"""Prepare two counterbalanced, blinded review sheets from paired summary JSONL."""

import argparse
import csv
import json
import random
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "docs/eval/summary-models.jsonl"
MODELS = ("fast", "large")
QUESTIONS = ("supported", "numbers", "uncertainty", "new_information", "helps_choose")


def prepare(rows, out, seed=None):
    rng = random.Random(seed)
    paired = []
    missing = []
    seen = set()
    for row in rows:
        code = row["id"]
        if code in seen:
            raise ValueError("Duplicate story identifier")
        seen.add(code)
        absent = [
            m
            for m in MODELS
            if not (row[m]["brief"].strip() and row[m]["headline"].strip())
        ]
        if absent:
            missing.append([code, " ".join(absent)])
        else:
            paired.append(row)
    rng.shuffle(paired)
    offset = rng.randrange(2)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    key = [["id", "reviewer_1_a", "reviewer_2_a"]]
    for reviewer in range(2):
        labels = ["id", "source"]
        for side in ("a", "b"):
            labels += [f"{side}_{q}" for q in ("headline", "brief", *QUESTIONS)]
        sheet = [labels + ["prefer", "evidence"]]
        for i, row in enumerate(paired):
            first = (i + offset + reviewer) % 2
            if reviewer == 0:
                key.append([row["id"], MODELS[first], MODELS[1 - first]])
            fields = [row["id"], row["url"]]
            for index in (first, 1 - first):
                summary = row[MODELS[index]]
                fields += [summary["headline"], summary["brief"]] + [""] * len(
                    QUESTIONS
                )
            sheet.append(fields + ["", ""])
        write(out / f"reviewer-{reviewer + 1}.csv", sheet)
    write(out / "private-key.csv", key)
    write(out / "missing.csv", [["id", "missing"]] + missing)
    return len(paired), len(missing)


def write(path, rows):
    with path.open("x", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        for row in rows:
            # Spreadsheet readers may evaluate a headline as a formula.
            writer.writerow(
                [
                    "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v
                    for v in row
                ]
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--source", type=Path, default=SOURCE)
    args = parser.parse_args()
    with args.source.open(encoding="utf-8") as stream:
        pairs, excluded = prepare(map(json.loads, stream), args.directory)
    print(f"{pairs} pairs, {excluded} incomplete. Keep the key and exclusions private.")

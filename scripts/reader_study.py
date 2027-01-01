"""Private, offline worksheet for the 20-reader trial. No network or account joins."""

import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import date
from statistics import median

FIELDS = (
    "code channel invited started observed cadence useful_seconds returned_day "
    "useful_return_day rating preference would_buy paid misses reviewed "
    "active_minutes useful_picks scheduled delivered"
).split()


def summarize(rows, as_of):
    seen = set()
    groups = defaultdict(list)
    for source in rows:
        row = {k: v.strip() for k, v in source.items()}
        for key in ("code", "channel"):
            if not re.fullmatch("[a-z0-9-]{1,32}", row[key]):
                raise ValueError(f"invalid {key}")
        if row["code"] in seen:
            raise ValueError("one row per invitation")
        seen.add(row["code"])
        invited = date.fromisoformat(row["invited"])
        start = date.fromisoformat(row["started"]) if row["started"] else None
        if invited > as_of or (start and not invited <= start <= as_of):
            raise ValueError("invalid invitation or start date")
        if not start and any(row[k] for k in FIELDS[5:]):
            raise ValueError("cannot report outcomes without a start")
        for k in ("observed", "would_buy", "paid"):
            if row[k] not in {"", "yes", "no"}:
                raise ValueError(f"invalid {k}")
        if row["preference"] not in ("", "timed", "newest", "tie"):
            raise ValueError("invalid preference")
        if row["cadence"] not in ("", "weekly", "daily", "app"):
            raise ValueError("invalid cadence")
        age = (as_of - start).days if start else -1
        for k in (
            "useful_seconds",
            "returned_day",
            "useful_return_day",
            "rating",
            "misses",
            "reviewed",
            "useful_picks",
            "active_minutes",
            "scheduled",
            "delivered",
        ):
            row[k] = int(row[k]) if row[k] else None
            if row[k] is not None and row[k] < 0:
                raise ValueError(f"negative {k}")
        for k in ("returned_day", "useful_return_day"):
            if row[k] is not None and not 8 <= row[k] <= min(age + 1, 14):
                raise ValueError(f"invalid {k}")
        if row["rating"] is not None and not 1 <= row["rating"] <= 5:
            raise ValueError("rating outside 1–5")
        if (row["delivered"] or 0) > (row["scheduled"] or 0):
            raise ValueError("more deliveries than scheduled")
        row["age"] = age
        groups["total"].append(row)
        groups["channel/" + row["channel"]].append(row)
        if start:
            groups["cadence/" + (row["cadence"] or "unknown")].append(row)
    groups["total"]
    return {name: metrics(group) for name, group in groups.items()}


def metrics(group):
    eligible = [r for r in group if r["age"] >= 14]
    times = [
        r["useful_seconds"]
        for r in group
        if r["age"] >= 1
        and r["useful_seconds"] is not None
        and r["useful_seconds"] < 86400
    ]

    def total(k):
        return sum(r[k] or 0 for r in group)

    return dict(
        invited=len(group),
        started=sum(bool(r["started"]) for r in group),
        observed=sum(r["observed"] == "yes" for r in group),
        eligible_24h=sum(r["age"] >= 1 for r in group),
        useful_24h=len(times),
        median_seconds_among_successes=median(times) if times else None,
        eligible_14d=len(eligible),
        returned=sum(
            bool(r["returned_day"] or r["useful_return_day"]) for r in eligible
        ),
        useful_return=sum(bool(r["useful_return_day"]) for r in eligible),
        rated=sum(bool(r["rating"]) for r in group),
        useful_ratings=sum((r["rating"] or 0) >= 4 for r in group),
        prefer_timed=sum(r["preference"] == "timed" for r in group),
        preference_answers=sum(bool(r["preference"]) for r in group),
        would_buy=sum(r["would_buy"] == "yes" for r in group),
        paid=sum(r["paid"] == "yes" for r in group),
        misses=total("misses"),
        reviewed=total("reviewed"),
        useful_per_10_minutes=round(
            total("useful_picks") * 10 / total("active_minutes"), 2
        )
        if total("active_minutes")
        else None,
        delivered=total("delivered"),
        scheduled=total("scheduled"),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?")
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    if not args.csv:
        print(",".join(FIELDS))
    else:
        with open(args.csv, newline="", encoding="utf-8-sig") as stream:
            print(json.dumps(summarize(csv.DictReader(stream), args.as_of), indent=2))

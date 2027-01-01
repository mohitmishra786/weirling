"""Offline comparison. From backend run python -m scripts.bench_citations."""

import gzip
import json
import os
from statistics import median
from time import perf_counter
from unittest.mock import patch

from app.services.ingestion.extract import extract_html
from app.services.ingestion.golden import REAL_PAGES


def main():
    pairs = []
    differences = []
    pages = json.loads((REAL_PAGES / "manifest.json").read_text())
    for index, page in enumerate(pages):
        markup = gzip.decompress((REAL_PAGES / (page["id"] + ".html.gz")).read_bytes()).decode()
        runs = [[], []]
        results = {}
        for trial in range(3):
            for flag in (0, 1) if (index + trial) % 2 else (1, 0):
                with patch.dict(os.environ, FAST_CITATION_CLEANER=str(flag)):
                    start = perf_counter()
                    results[flag] = extract_html(markup, page["url"])
                    runs[flag].append(1000 * (perf_counter() - start))
            if results[0] != results[1]:
                differences.append(page["id"])
                break
        if page["source"] == "wikipedia":
            pairs.append(tuple(map(median, runs)))
    print("pages", len(pages), "differences", sorted(set(differences)))
    print(
        "Wikipedia pages", len(pairs), "paired medians ms", *map(median, zip(*pairs, strict=True))
    )
    if differences:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

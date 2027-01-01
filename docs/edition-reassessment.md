# Weirling edition and first-read reassessment

**1 January 2027 · Base [5df0f75](https://github.com/mohitmishra786/weirling/commit/5df0f75c9056d4c71564dc9c8a67c788bc26aaf2)**

The branch makes a timed edition available before registration, starts imports
as soon as sources are confirmed and preserves the edition people came from.
The strongest measured improvement is the drop in database work. **Growth,
reader preference, time to first useful choice in production and retention
remain unmeasured.** The public site was inspected on 31 December. The new
experience was tested locally and has not been released by this PR.

## What changed against the implementation queue

| Area | Implemented and checked | Remaining evidence or decision |
|---|---|---|
| 1. Entry | Buttons and forms follow open, invite, closed, unknown and first-owner states. An invite request opens email. | Check receipt at the hosted mailbox. Never count a mail link click as a successful request. |
| 2. Trust | Guest capture observed Cloudflare Web Analytics and a successful RUM request. Updated provider, privacy, newsletter and cookie information. Added a browser check. | Operator to confirm hosting terms, retention and intended proxy settings on authenticated pages. |
| 3. Exposure | Read-only requests no longer mark a whole edition viewed. Visible cards are reported to an owner-checked endpoint. Email actions and reader navigation retain edition context. | Compare post-release measures separately from the old series. Test legacy messages in a real inbox. |
| 4. Limits | Apply reading time before source limits. Respect item caps and zero discovery even when learning. Preserve shorter candidates. | Ask readers which important stories fell outside their budgets. |
| 5. Reasons | Use stored weighted signals and common fallback labels. Suppress claims with no supporting data. | Have readers explain the first pick without opening the detailed panel. |
| 6. Useful reading | Count a positive response to one item belonging to that reader's edition. Group by current cadence, show unanswered and retain unfinished accounts. | Rates before rollout lack the new event. Allow 24 hours for activation, 14 days for week two and two scheduled deliveries for weekly readers. |
| 7. Recovery | Retry setup, loading and writes. Preserve prior results. Confirm save or rating after success. Keep failures identifiable by file. | Exercise real network loss and recovery on mobile. |
| 8. First session | Try /sample with no account. Five, ten and twenty minutes select one, three and four fictional stories. Try reading, saving, rating, omissions and email locally. Add sources before choosing a budget and delivery. Keep advanced setup. | Compare unassisted completion with the previous flow. |
| 9. Card state | Batch saved and rating state with per-user scoping and demo handling. No per-card state requests on mount at 5, 12 or 30 items. | Watch payload size and conflicts from multiple devices. |
| 10. Continuity | Previous, next, return focus, skip and undo, grouped coverage, longer stories and source recovery. Historical per-item omission records expire after 14 days in daily cleanup. | Check cleanup runs and sampled grouping errors. Old editions cannot recover missing evidence. |
| 11. Email | One lead and up to two compact entries for timed mail. Render to a 90,000-byte HTML budget. Preserve full edition and delivery links. | Capture final MIME, link rewriting, clipping and unsubscribe behavior in Gmail, Outlook and Apple Mail. |
| 12. Ingestion | Time queue, fetch, extraction, ranking and first preview. Limit host concurrency, reuse fresh work, respect backoff, surface a first allowed item with hostname and time when available. | Trace real cache hits, throttling, failures and first readable content in staging. |
| 13. Build | Defer optional briefing work until placement, skip private material, bound waiting and batch writes. Check saved/rated history. | Measure actual provider calls, billed tokens, timeouts and cost per useful edition. |
| 14. Study | Added opt-in, partner codes, [reader protocol](reader-study.md), offline cohort calculator and two blinded review sheets. | Requires 20 volunteers, 10 observed walkthroughs, 14 days, two reviewers and five separate partner agreements. No recruitment, payments or results are claimed. |
| 15. Extraction | Trial a bounded citation cleaner behind an opt-in flag, with fallback, paired page checks and malformed markup tests. | Keep off pending memory, workload mix and broader formatting checks. |
| 16. Discovery | Six comparisons, corrected NewsBlur copy, canonical links, illustrated Feedly and newsletter guides. | Verify live forwarding and compare channels by retained readers. Illustrations use simulated data. |

## Before and after on the same machine

The existing benchmark seeded 200 feeds with five items each and five users
on a disposable local PostgreSQL database with pgvector. The base ran first
from an archive, followed by this branch. Both used the migrated schema,
a single process, one OpenBLAS thread, local fallback and no paid API calls.
Run from backend with development settings and an isolated database.

```sh
OPENBLAS_NUM_THREADS=1 python -m scripts.bench_digest_build --users 5 --feeds 200 --per-feed 5 --repeat 3
python -m scripts.bench_first_import
python -m scripts.bench_citations
```

| Local measure | Base | Branch |
|---|---:|---:|
| Five complete builds, median | 3,747 ms | 3,008 ms |
| Slowest build | 3,913 ms | 3,335 ms |
| Five builds, wall clock | 17.7 s | 13.7 s |
| SELECT statements across five builds | 185 | 90 |
| INSERT statements across five builds | 310 | 25 |
| Placement, impression and interaction inserts | 300 | 15 |
| Last edition size | 20 | 20 |
| Ranking alone, three calls, median | 301 ms | 205 ms |

Count SQLAlchemy engine statement starts between the rank summary and the
build summary, excluding transaction control, setup and cleanup. This yielded
495 versus 115 statements. Do not add the placement row again. It is part
of INSERT. Timings include SQL logging, cache order effects and run-to-run
variance. A separate contended run had a 7.48 s median on this branch. Five
builds cannot establish a production p95 or attribute all gains to this patch.

### First import

The scheduler replay uses two feeds per host, a 100 ms slow poll, 5 ms normal
polls and simulated zero-item results for throttling, failure and duplicates.
Reuse skips four of five targets after the first ten. One local pass with
concurrent test load gave the following wall times in milliseconds.

| Feeds | Serial cold | Two slots cold | Four slots cold | Two slots with reuse | First new item, two cold slots |
|---:|---:|---:|---:|---:|---:|
| 10 | 206 | 137 | 111 | 106 | 56 |
| 100 | 693 | 360 | 175 | 180 | 22 |
| 500 | 5,303 | 2,423 | 1,544 | 520 | 66 |

These values measure scheduling only. No external feeds, parser, ML worker,
database, actual HTTP response or browser are involved. The first ten feeds
are unchanged in both modes, so differences at ten reflect timing noise.
Keep FIRST_IMPORT_CONCURRENCY at two until staging shows available capacity.
A value of one restores serial scheduling within each import.

### Reading, email and extraction

- The long, localized 30-story fixture rendered 18,122 UTF-8 bytes with a
  time budget and 88,088 bytes without one. The size and layout limits left
  27 and six items respectively for the web edition. Separate mixed-paper
  coverage exercises the paper limit. Provider encoding can increase size.
- The paired cleaner trial returned identical extracted text on 52 captured
  pages. The 13 Wikipedia pages went from roughly 502 to 171 ms median in
  this run. This is a subset, with no evidence of its production traffic
  share. Keep FAST_CITATION_CLEANER unset. Before enabling, add a larger
  multilingual, code, table, right-to-left and publisher-restriction corpus.
- Browser timing entries weirling-first-card, weirling-edition-ready and
  weirling-save-confirmed support local investigation. They do not establish
  signup-to-value or emit a successful invite. Keep anonymous sample activity
  out of the account funnel.

## Release order and decision

1. Back up and migrate to Alembic 0050 before the API and workers. Local tests
   covered a clean upgrade, downgrade to 0049 and upgrade again. Deploy the
   browser after the API. Confirm scheduled cleanup, including omitted items.
   Roll back application code first. Downgrading drops stored coverage.
2. Confirm the hosted registration state, mail receipt, allowlisted providers,
   proxy injection and analytics disclosure. Test a limited real import and
   a delivered email before opening access. Keep private URLs and article text
   out of logs and partner reporting.
3. Compare matched ranked and chronological editions under equal budgets.
   Use the [roadmap thresholds](ROADMAP.md) and record misses alongside
   helpful choices, delivery failures and cost. Keep nonrespondents visible.
   Do not infer usefulness from a save, a click or a preview.
4. Prioritize inaccurate omissions, privacy problems, failed delivery and
   slow first reads before expanding acquisition. Only widen a channel once
   actual readers return. A missing response is unknown.

## Verification boundaries

- The production frontend build passed. Local Chromium with simulated guest
  responses exercised invite routing, saving, rating, completion, omissions,
  email and budget changes at 320, 390 and 1366 px. No overflow was detected.
  At 320 px the automated WCAG A/AA checks returned no violations on home,
  sample, comparisons, NewsBlur, both guides, invite, register and login.
  These checks do not cover assistive technology or actual inbox clients.
- The initial lite backend suite had 1,133 passes, one skip and six failures.
  Coverage was 88.1% with all 14 module floors met. After corrections all six
  failing files passed in a focused 87-test run. Later runs covered omission
  expiry, owner boundaries, sources, first-read status and privacy. These
  runs overlap. The full suite still needs the clean CI run on the final SHA.
- Both offline study tools have passing unit checks. The blind review
  generator produced two sheets for 41 complete pairs and separated nine
  incomplete results. No reviewer scores were generated.

### Final local follow-up

All 191 Vitest tests and 10 Chromium scenarios passed. Frontend lint reported
two warnings and no errors. The first GitHub run flagged three backend type
errors. The corrections passed ten targeted scheduler, rendering and time
budget tests. The CI mypy command passed on all 203 source files locally.

A follow-up phone trace identified a 44 px jump when invite actions loaded.
Grouping those links and limiting the background photo to wider screens
reduced the resource transfer total from 543,633 to 444,001 bytes. Across
three fresh browser contexts per build, median cumulative layout shift fell
from 0.110 to zero. Median largest contentful paint went from 3.49 to 3.28 s,
still above 2.5 s. This comparison is between two local PR builds. Chromium
used a 360 x 740 viewport, 4x CPU slowdown, 150 ms latency, 1.6 Mbps download
and a simulated guest invite response. Other checks shared the machine. Check
field percentiles after rollout before attributing a speed change to this work.

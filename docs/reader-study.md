# Two weeks with a timed reader

Status at implementation is **unstarted**. There are no enrollment or payment
observations. The [roadmap](ROADMAP.md) defines the proposed decision for 20
invitees. [#132](https://github.com/mohitmishra786/weirling/issues/132) describes
a previous 12-person protocol with a past readout date. Keep its unassisted
walkthrough, daily rating and exit interview. Do not pool the denominators or
mark that issue complete until a decision and a dated readout exist.

## Before recruitment

1. Verify hosted access, account capacity, test delivery, data deletion and a
   working reply mailbox. Date and freeze thresholds, cohort, consent and
   data-expiry date before invitation one. Assign random study codes. Keep
   contact details in a separate restricted list. No reading history, titles,
   screenshots or private URLs in the worksheet.
2. Ask for volunteers via /waitlist. Aim for ten existing RSS readers and ten
   newsletter-heavy readers, including people outside engineering. Confirm
   consent before observation. Ask ten to show their current routine, their
   available time and one near miss. Let them import without coaching. Record
   where they stop and whether they can explain the first pick and its cost.
3. Ask up to five consenting writers to curate a small public feed list.
   Use /waitlist?pack=pack-1 through pack-5, one per agreement. The code is
   included only in a voluntary email subject. Record acceptance and terms
   separately. Offer attribution and link to the original issue. Agree any
   compensation before publication. Allow review and removal before subscription.
   [#226](https://github.com/mohitmishra786/weirling/issues/226) needs five actual
   agreements. Stop a pack that brings requests but repeated misses or no returns.

Suggested invitation

> Do you lose important stories in your RSS reader or inbox? Try a short
> edition for two weeks and tell us about the stories it misses. You can stop
> at any time. Reply for the schedule, privacy details and a sample before
> deciding. No feed list needed.

## Measure the same opportunity

- Alternate which version appears first across study codes. Freeze the same
  eligible pool before ranked truncation, group identical coverage once and
  apply the same full-read budget, source limits and exclusions. Show one
  chronological and one personalized list without method labels. Compare the
  lists before anyone reads them. Ask which to keep and which essential pick
  was lost. Use unique matched days to avoid counting rereads as successes.
- Ask daily how many of the first five available stories were wanted, with
  actual list length as the denominator. Ask for an overall 1 to 5 and any
  important omission. Record a positive explicit rating on an actual pick
  within 24 hours as first utility. Track skips and unanswered surveys separately.
  Weekly readers also need outcomes for their next two scheduled editions.
- At exit ask which list to keep, a final 1 to 5, and prices that feel too cheap,
  good value, expensive and too expensive. Ask whether they would buy.
  Only count a settled transaction as paid. Respect withdrawal and delete the
  contact key and raw notes at the agreed date.

## Run the readout

Use a private directory outside the repository. Use one row per invitee.

```sh
umask 077
python scripts/reader_study.py > "$PRIVATE_DIR/invites.csv"
python scripts/reader_study.py "$PRIVATE_DIR/invites.csv" --as-of 2027-02-01
```

Use lowercase codes, channel slugs, ISO dates and the last fully observed day
for the cutoff. Enter started on registration. Leave unanswered fields blank.
Use yes/no for observed, would_buy and paid. Cadence is app, daily or weekly.
Record elapsed seconds to confirmed first value, first return and useful return
during days 8 to 14 as day numbers, final rating and timed/newest/tie preference.
Enter total essential misses, reviewed editions, active minutes, useful picks
and scheduled versus successful test deliveries as paired counts. Reconcile
with timestamps before publishing at a window boundary. Suppress small groups
in public results. Compare channels on useful week-two returns per mature
starter, alongside invited and started counts. Do not infer significance.

Review against 16 useful first editions with median success under 300 seconds,
10 week-two returns, 14 ratings of 4 to 5, 12 timed preferences and 5 willing to
buy, each out of 20 invited. Report 99% test delivery against actual scheduled
volume. Pause on private content leakage, invented recommendations or repeated
essential misses. Publish the denominator, nonresponses, costs, real payments,
uncertainty and decision in PROGRESS only after the observation window closes.

## Extraction trial

Leave `FAST_CITATION_CLEANER` unset for the baseline. Run
`python -m scripts.bench_citations` from backend with the project dependencies.
The comparison alternates order and checks complete extraction results, including
whitespace and method. Count eligible requests and fallbacks in worker logs.
Enable with value 1 on a test worker only after checking actual citation share,
peak memory under concurrent load, nested references, attribution, code, tables
and multilingual output. Revert by unsetting the flag and restarting that worker.

## Blind review of factual support

Run `python scripts/blind_summaries.py /path/to/new-private-directory`.
Give each reviewer only their own CSV. The two sheets swap A and B for every
story. Keep the key hidden until both sets of scores and adjudications are
recorded. The bundled public set has 41 complete pairs. Keep the nine missing
completions in the reliability count. They have no preference score. To add
authorized newsletter and multilingual fixtures, pass a local JSONL file of
the same shape with `--source`. Keep private source material out of Git.

Check each summary against the source. Mark each field yes, no or unclear for
factual support, preserved numbers and units, preserved uncertainty, new
information beyond the title and usefulness in choosing whether to read.
Enter A, B, tie or neither, with the supporting passage. Flag consequential
errors immediately. Realign by story and model using the key, record reviewer
agreement before resolving differences and preserve unresolved ties. Pause
rollout on an invented recommendation or disclosure of private content.

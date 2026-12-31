# Weirling roadmap

Updated 13 December 2026. The next beta asks whether readers can stay informed
in ten minutes a day and still trust what they missed. Start with developers
and people who follow many technical newsletters. The schedule below starts
when the VPS is available. Dates are planning estimates.

## 1. Get the hosted beta running (weeks 1 and 2)

Use [one VPS and Cloudflare](deploy/vps.md) for weirling.com. The target is
OVHcloud VPS-2, bought in December 2026 at ₹953/month before GST.
Keep the existing domain, mailboxes, PostgreSQL, Redis, Python workers and
Next.js. Keep personal Docker installations independent.

- [x] Prepare a Compose overlay and migration checklist for the existing domain.
- [ ] Verify the old volumes, rehearse restoration, record a rollback point and
  establish a new nightly encrypted backup with a monthly restore drill.
- [ ] Provision and test the host. Measure idle and peak memory, queue age,
  extraction throughput, disk growth and cost per active reader. Run one
  complete scheduled cycle with exactly one delivered digest per test account.
- [ ] Verify a real newsletter body, sender, links, retry and unsubscribe
  handling. Add per-sender arrival history and flag gaps relative to the
  sender's normal schedule. Keep inbound support off until it works end to end.
- [ ] Reconcile open issues against shipped code. Verify billing cancellation,
  export, deletion, trial expiry, operator alerts and provider disclosures.

**Exit test:** restore a backup independently and demonstrate import, reading,
feedback and scheduled mail on the new host. Keep an external health check.

## 2. Make the digest finishable (weeks 3 and 4)

- [x] Add an optional 5, 10, 20 or 45 minute reading budget per digest.
  Existing users start unlimited. The item-count preference remains active.
  The builder skips articles that do not fit, charges five minutes for missing
  estimates and keeps skipped articles in the feed. Estimates apply to full
  reads. A short budget can yield an empty edition. With a budget, even one
  article qualifies for email. Empty and in-app-only editions stay in the app.
- [ ] Let readers mark a source or author as essential. Show overflow in a
  separate list when a must-read item exceeds the budget. Give readers a
  choice before extending the session.
- [ ] Add **What did I miss?** with articles received, duplicates grouped,
  exclusions by reason and failed sources. Link to the chronological feed.
  Distinguish items omitted before scoring from lower-ranked items.
- [ ] Check whether the ten-newest-per-feed candidate limit hides earlier useful
  work. Placement separately defaults to three per source. Test a mix of recent and relevant items. Compare newest-first, source
  priorities and personalization on the same eligible pool **before** ranked
  truncation. Report missed articles as well as completion.
- [ ] Improve first-run import, mobile reading, a sample digest without login
  and visible progress toward the first useful edition. Expand extraction
  tests to newsletters, code, tables, Ghost, WordPress and multilingual pages.

**Exit test:** someone can import feeds, finish a short edition and find a
skipped article without help. Confirm the same selection in email and web.

## 3. Test the product with real readers (weeks 5 to 8)

Follow the [reader study protocol](reader-study.md). Invite 20 people, observe ten current reading workflows and collect two weeks
of feedback. Ask for one important missed story per reader. Track useful reads
per ten minutes, reported misses, time to first useful digest and return visits.
Count everyone invited separately from everyone who actually starts.

Proposed decision thresholds for 20 participants, not measured results:

| Outcome | Target |
|---|---|
| Receive a useful first digest | At least 16 of 20, median under five minutes |
| Return in week two | At least 10 of 20 |
| Rate the digest useful | At least 14 of 20 |
| Prefer the timed digest to newest-first | At least 12 of 20 |
| Would purchase early access | At least 5 of 20 |

Record actual payments separately from stated intent. Check at least 99% of
scheduled test deliveries succeed and report the denominator. If readers
regularly miss essential stories, fix coverage before expanding acquisition.
Measure provider costs before revising quotas or committing to discounts.

## 4. Help readers understand and remember (weeks 9 to 12)

### Article to cards

Start with a reader action called **Make a deck**. The first version converts
one article into three to seven editable cards on demand. Keep the deck
private and preserve the link to the original article on every card.

| Card | Example for an article about database indexes |
|---|---|
| Main idea | An index can reduce how many rows a query examines. |
| Explanation | The database can use a smaller lookup structure to locate matching rows. |
| Trade-off | Extra indexes take space and add work to writes. |
| Check your understanding | Why might a database still scan the whole table? Reveal the article's answer. |

Use only claims supported by the selected article. Include a source passage
or section link, distinguish extracts from generated explanations and allow
edit, delete and regenerate. Start with extractive cards when AI is off.
Ask before sending private newsletter content to an external model. Respect
publisher display limits and account deletion. Show when the article is too
short to support a deck. Cache by article revision and reader, count generation
against a budget and avoid background generation for every incoming item.

**Prototype test:** readers can explain the idea a day later, trace each
claim to the article and correct a card. Compare recall and time against
reading the regular summary. Only pursue spaced repetition, Anki or Markdown
export and presentation slides if readers return to their decks.

### Follow stories across days

- [ ] Show what changed since the last read, with a source beside each change.
- [ ] Resurface one relevant saved article and separate reference saves from
  items the reader wants to finish.
- [ ] Add interests that expire automatically, a vacation catch-up digest and
  a weekly review of useful and quiet sources.

## Later, after validation

Test translation, audio briefings and knowledge-tool exports against demand.
Keep native mobile apps, team features, larger embeddings and infrastructure
splitting behind measured need. Before wider launch, verify the operating
costs, restore results, published disclosures and external review.

The [September assessment](archive/2026-09/readprism-roadmap.md) is historical.
Use the [engineering log](PROGRESS.md) and [decisions](adr/index.md) for context.

# Email client check

The digest email is checked automatically on every change (snapshot, table
layout and inline styles, dark-mode CSS, and rendering in Chromium and
WebKit at desktop and phone widths, light and dark). Real mail clients
still need a person, because each rewrites HTML its own way (Outlook
desktop renders with Word).

## How to run the check

1. Configure SMTP for this instance (see [Deployment](DEPLOYMENT.md)).
2. Send the reference email to your test inboxes:

       cd backend && python scripts/send_test_digest_email.py you@gmail.com you@outlook.com you@icloud.com

3. Open it in each client below, in light and dark mode, and fill in the table.

## What to look for

- Each card shows its title, meta line, summary with the "AI summary" label, and "Why: …" line.
- The four buttons (Read in Weirling, Useful, Not for me, Save) are visible, tappable, and wrap to a second row on a phone, never sideways.
- In dark mode, text is readable, cards are dark (not white boxes), and links are light blue.
- The discovery badge says where the item came from.
- The footer links (fix sources, manage preferences, unsubscribe) work.
- The inbox preview line shows the top story, not template text.

## Results

| Client | Light | Dark | Phone | Checked by / date | Notes |
|---|---|---|---|---|---|
| Gmail (web) | | | | | |
| Gmail (iOS / Android app) | | | | | |
| Outlook (web / new Outlook) | | | | | |
| Outlook (Windows desktop, Word engine) | | | | | |
| Apple Mail (macOS) | | | | | |
| Apple Mail (iOS) | | | | | |

## Size and edition continuity

Timed editions show at most three stories with full actions on the first.
Uncapped editions compact secondary cards if needed, then keep the longest
ordered prefix that fits 90,000 UTF-8 bytes after rendering. Paper omissions
are counted separately. The text alternative follows the same selection.
A template failure sends only essential links and the configured address.

Run the localized fixture with `pytest -s tests/test_utils/test_email_template.py`
from backend. Check a real timed and uncapped test delivery in each client above.
Record decoded HTML bytes after any provider rewriting, clipping, visible footer,
the exact edition on click, and unsubscribe behavior. Keep delivery disabled
for the test account after the check. Never commit messages with signed links.

# Deploy weirling.com on one VPS

**Planned hosted beta, December 2026.** The existing domain stays with its
registrar. This guide describes the target deployment. It does not establish
that a server has been provisioned, DNS has moved or a restore has succeeded.
For a personal installation use [Install & run](../DEPLOYMENT.md).

## The server

**OVHcloud VPS-2**, Linux x86-64, 4 vCPU, 8 GB RAM and 75 GB NVMe, bought in
December 2026 at ₹953/month before GST, billed monthly. Avoid a long
commitment until peak load is measured.
No new domain or GPU is needed. Budget separately for renewals, mailboxes,
usage above free allowances and optional inference.

Use Docker Compose on one host. Keep local semantic embeddings and the three
separate workers. Leave optional browser rendering off. Monitoring
(`docker compose --profile monitoring up -d prometheus grafana`) is capped at
1 GB here, and Grafana is reachable only over SSH:
`ssh -L 3002:127.0.0.1:3002 <server>`, then <http://localhost:3002>. A server failure stops the entire app, so off-site recovery and
independent uptime checks are part of the deployment.

| Destination | Route or storage |
|---|---|
| weirling.com | Cloudflare Tunnel to http://127.0.0.1:3001 on the VPS |
| www.weirling.com | Redirect to the apex, preserving path and query |
| api.weirling.com | Same tunnel to http://127.0.0.1:8000 |
| PostgreSQL with pgvector, Redis | Private Compose network, persistent Docker volumes |
| Existing human mail | Preserve the current MX, SPF, DKIM and DMARC records |
| Outbound app mail | Resend over HTTPS from a verified sending domain |
| inbox.weirling.com | Reserved for a separately tested newsletter receiver |
| Disaster recovery | Encrypted backups in a private Cloudflare R2 bucket |

## 1. Record the starting state

- Save the DNS zone, nameservers, DNSSEC state, TTLs, current image versions,
  providers and rollback routes. Verify which endpoints actually serve traffic.
  An offline prior service cannot be used as a working fallback until tested.
- Check the [previous Railway and Vercel layout](railway-vercel.md). Preserve
  source volumes even when services are offline. Determine whether any real
  data exists before choosing a fresh install. Record PostgreSQL major version,
  pgvector version, Alembic revision and counts of users, subscriptions, sources,
  saved items and digests. The base Compose database is PostgreSQL 16. Resolve
  any newer source version before restoring.
- Record the original application encryption key and other required settings
  separately from the database. A newly generated key cannot decrypt stored
  provider keys. Record billing callbacks and outstanding deliveries.
- Rehearse a custom-format PostgreSQL dump and restore with a disposable,
  isolated database. Check counts and sample records, then time the restore.
  Keep email delivery and scheduled jobs off during rehearsal.

## 2. Prepare a clean VPS checkout

Use a supported Linux distribution, Docker Engine, Compose 2.24.4 or later
(for `!override`), Git, OpenSSL and a host-installed
[cloudflared](https://developers.cloudflare.com/tunnel/get-started/).
Use a reviewed commit containing the VPS overlay and migration 0049.
Run in the repository root on the new server. Start with a fresh project and
empty volumes. The commands below do not apply to existing local installations.

```bash
./scripts/init_env.sh
# Run once for an empty database. Keep the same password on subsequent upgrades.
grep -q '^VPS_DB_PASSWORD=' .env || printf 'VPS_DB_PASSWORD=%s\n' "$(openssl rand -hex 32)" >> .env
```

Edit the existing entries in the private `.env` before the first application
start. Preserve the original `SECRETS_ENCRYPTION_KEY` on a migration. Configure
`REGISTRATION_INVITE_CODES`, `EMAIL_PROVIDER=resend`, `RESEND_API_KEY`,
`FROM_EMAIL`, reply and support addresses, the physical address and grievance
contact. Leave AI keys empty during rehearsal. With a model enabled, keep
the default `DIGEST_LLM_SUMMARY_LIMIT=20`, and measure actual spend. It covers
the default 12-item digest. A reader who picks up to 30 items, or has used the
day's AI allowance, gets extracts for the rest.

The overlay sets hosted production mode, the public URLs and secure cookies.
Sign-up is open and free, within limits set in the same file:

| Limit | Value | Change it with |
|---|---|---|
| Accounts | 50 | `VPS_MAX_ACCOUNTS` in `.env` |
| AI spend a day, all readers | $2 | `VPS_LLM_DAILY_BUDGET_USD` in `.env` |
| Per reader | 300 feeds, 50 creators, 60 AI summaries a day | `HOSTED_PLAN_QUOTAS` in `compose.vps.yml`, and the numbers on the home page |
| Sign-ups per address | 5 a minute, 20 a day | `RATE_LIMIT_REGISTER_PER_MINUTE`, `RATE_LIMIT_REGISTER_PER_DAY` |

The account limit keeps daily email under the 100 a day that Resend's free
plan allows. Restart the backend and workers after changing a value. Keep the
API reachable only through the tunnel: sign-up limits trust Cloudflare's
`CF-Connecting-IP` header.

The overlay also overrides the example's paused-account deletion setting
with zero until you explicitly set `VPS_PAUSED_DELETE_DAYS`. Review restored
trial dates and plan state before resuming scheduled work. Paused accounts
can still lose updates when trials end. Agree on beta trial duration and
communicate the retention policy before inviting anyone.

```bash
export VPS_RELEASE="$(git rev-parse --short=12 HEAD)"
export COMPOSE_FILE=docker-compose.yml:compose.vps.yml
docker compose config --quiet
docker compose build backend frontend
docker compose up -d --wait db redis
```

Repeat both exports in each new shell. The workers and Beat use the same
locally built backend tag. The overlay builds it with `TORCH_CPU=1`, which
leaves out the CUDA libraries. The frontend build embeds the API hostname.
Rebuild after changing it. Do not run the all-in-one stack alongside this one.

## 3. Restore and switch over

1. Announce a write freeze. Stop the old Beat, drain existing workers, pause
   inbound delivery and stop old writers. Take a final consistent dump using
   a compatible pg_dump client. Transfer it privately and verify its checksum.
   Keep the source and its backup intact. For a confirmed empty deployment,
   skip the restore.
2. Restore once into the empty target. Use a fresh Redis instance for the
   move so old tasks cannot replay. Readers will need to sign in again.
   Reconcile pending jobs and notify readers about expired sign-in links.
3. Run the following from the same shell. Stop on any error.

```bash
# Migration only. Supply the path to the verified custom-format dump.
docker compose exec -T db pg_restore --exit-on-error --single-transaction --no-owner --no-privileges -U readprism -d readprism < /path/to/final.dump
# Both migration and fresh installation
docker compose up -d --no-build --pull never --wait backend frontend
curl -fsS http://127.0.0.1:8000/health
curl -fsS -o /dev/null http://127.0.0.1:3001/
docker compose exec -T db psql -U readprism -d readprism -c 'SELECT version_num FROM alembic_version'
```

4. Compare post-migration counts with the source. Check owner identity and
   stored provider settings. For a fresh database, create the owner privately
   before allowing public traffic. The first account can register without an
   invite. Use restricted operator access during smoke testing.
5. If DNS is moving to Cloudflare, copy and compare all records first and
   coordinate DNSSEC with the registrar. Keep existing web destinations until
   the zone is active. Configure the two [tunnel routes](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/)
   above, the www redirect and host service restart. Bypass caching for API
   and authenticated responses. Verify HTTPS, cookies, sign-in, assets, mail
   and account export before opening traffic.
6. Start workers, then exactly one scheduler. Confirm only one environment
   can send mail or process billing events.

```bash
docker compose up -d --no-build --pull never --wait worker-scrape worker-embed worker-digest
docker compose up -d --no-build --pull never beat
docker compose ps
```

7. Test a real feed import, article extraction, semantic ranking, feedback,
   a time-limited digest and exactly one scheduled email to a test account.
   Test a reboot. Monitor one complete daily cycle before retiring any old
   service. Keep backups and prior images through the rollback window.

## 4. Mail and recovery gates

Keep inbound newsletters disabled until a real forwarded HTML message can be
read in the app. A subject-only test proves routing, not article extraction.
The Cloudflare parser still needs an Email Worker bridge. Check
[MX compatibility](https://developers.cloudflare.com/email-service/configuration/subdomains/)
without displacing human mail. Configure both `NEWSLETTER_DOMAIN` and
`NEWSLETTER_INBOX_DOMAIN` consistently when ready. A direct Resend inbound
integration needs provider-specific event handling and a separate
[body retrieval](https://resend.com/docs/dashboard/receiving/get-email-content)
step. Check duplicates, unverified recipients, dropped mail and retries.
[Resend quotas](https://resend.com/pricing) include received mail.

Before admitting beta users, schedule a nightly PostgreSQL dump and Redis
snapshot with the same Compose project. The existing backup script includes
the environment file. Encrypt locally before any off-server transfer, store
recovery keys independently and keep backups outside the checkout. Verify
upload integrity, alert on a missed backup and restore monthly into an
isolated environment. Start with 14 daily and four weekly recovery points.
Track storage against [R2 allowances](https://developers.cloudflare.com/r2/pricing/).
Target at most 24 hours of lost data and a four-hour restore. Measure both.
The Compose overlay alone does not configure backup automation or alerts:
`./scripts/setup_offsite.sh` does ([details](../DEPLOYMENT.md#off-site-copy-and-an-outside-alert)).

Monitor external web and API health, Beat heartbeat, queue age, disk growth,
peak memory, digest delivery failures and mail costs. Update the published
provider and retention disclosures to match the actual deployment before
inviting readers.

## Rollback

If smoke tests fail, stop target Beat and workers, block writes and preserve
the failed target for diagnosis. Before new writes, return traffic to a
verified previous environment and resume only its scheduler. If the new
database has accepted writes, first capture it and reconcile changes, billing
callbacks and sent mail. Prefer a compatible previous app build on the current
data when possible. If neither route is verified, keep maintenance mode while
restoring to a separate database. Never overwrite the only current copy.

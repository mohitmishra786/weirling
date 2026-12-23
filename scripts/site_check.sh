#!/usr/bin/env bash
# Loads the public site and API the way a visitor does, and tells an outside
# monitor (healthchecks.io) that both answered. The monitor emails when it
# hears of a failure, or hears nothing because the whole server is down.
#
# Settings come from /etc/weirling/offsite.env; weirling-site-check.timer runs it.
set -euo pipefail
: "${SITE_PING_URL:?not set; run scripts/setup_offsite.sh}"
WEB="${SITE_WEB_URL:?not set}"
API="${SITE_API_URL:?not set}"

problem() {  # prints what is wrong, or nothing
  local health
  curl -fsS -m 15 -o /dev/null "$WEB" 2>/dev/null || { echo "$WEB does not load"; return; }
  health="$(curl -fsS -m 15 "$API/health" 2>/dev/null)" || { echo "$API/health does not load"; return; }
  [[ "$health" == *'"status":"ok"'* && "$health" == *'"db":true'* ]] || echo "$API/health: $health"
}

found="$(problem)"
if [ -n "$found" ]; then
  sleep 20  # a restart or a dropped connection is not an outage
  found="$(problem)"
fi
if [ -n "$found" ]; then
  echo "$found"
  curl -fsS -m 10 --retry 3 -o /dev/null --data-raw "$found" "$SITE_PING_URL/fail" || true
  exit 1
fi
curl -fsS -m 10 --retry 3 -o /dev/null "$SITE_PING_URL"

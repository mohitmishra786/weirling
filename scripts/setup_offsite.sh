#!/usr/bin/env bash
# One-time setup, on the server, of nightly encrypted backups to Cloudflare R2
# and of the outside alert for a site that is down or a backup that is missed.
#
#   ./scripts/setup_offsite.sh
#
# Run it in your own terminal: it prints the recovery password once, and that
# password belongs in a password manager, not in a log or a chat.
# Safe to run again; Enter keeps a saved value.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
DIR="$PWD"
CONF=/etc/weirling/offsite.env
[ -t 0 ] || { echo "Run this in a terminal (with ssh, add -t)."; exit 1; }

command -v restic >/dev/null || { sudo apt-get update -qq && sudo apt-get install -y -qq restic; }

saved() {  # nothing on the first run, when there is no file yet
  sudo test -e "$CONF" || return 0
  sudo sed -n "s/^$1=//p" "$CONF"
}
ask() {  # ask VARIABLE "question" PATTERN [hidden]
  local value old
  old="$(saved "$1")"
  while true; do
    printf '%s%s: ' "$2" "${old:+ (Enter keeps the saved one)}"
    if [ "${4:-}" = hidden ]; then IFS= read -rs value; echo; else IFS= read -r value; fi
    value="${value:-$old}"
    [[ "$value" =~ $3 ]] && break
    echo "  That doesn't look right. Try again."
  done
  printf -v "$1" '%s' "$value"
}

ask R2_ACCOUNT_ID "Cloudflare account ID" '^[0-9a-f]{32}$'
ask R2_BUCKET "R2 bucket name" '^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$'
ask AWS_ACCESS_KEY_ID "R2 access key ID (hidden)" '^[A-Za-z0-9]{20,}$' hidden
ask AWS_SECRET_ACCESS_KEY "R2 secret access key (hidden)" '^[A-Za-z0-9/+=]{30,}$' hidden
export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
export RESTIC_REPOSITORY="s3:https://$R2_ACCOUNT_ID.r2.cloudflarestorage.com/$R2_BUCKET"
RESTIC_PASSWORD="$(saved RESTIC_PASSWORD)"
export RESTIC_PASSWORD="${RESTIC_PASSWORD:-$(openssl rand -hex 24)}"

echo "Checking the bucket..."
if ! restic cat config >/dev/null 2>&1; then
  restic init  # refuses if a repository with another password is there
fi

SITE_PING_URL="$(saved SITE_PING_URL)"
BACKUP_PING_URL="$(saved BACKUP_PING_URL)"
printf 'healthchecks.io API key (hidden; Enter to %s): ' \
  "$([ -n "$SITE_PING_URL" ] && echo 'keep the saved checks' || echo 'skip alerts')"
IFS= read -rs HC_KEY; echo
make_check() {  # make_check JSON: creates or updates a check, prints its ping URL
  printf 'header = "X-Api-Key: %s"\n' "$HC_KEY" \
    | curl -fsS -m 20 -K - -H 'Content-Type: application/json' -d "$1" https://healthchecks.io/api/v3/checks/ \
    | python3 -c 'import json, sys; print(json.load(sys.stdin)["ping_url"])'
}
if [ -n "$HC_KEY" ]; then
  [[ "$HC_KEY" =~ ^[A-Za-z0-9_-]{20,}$ ]] || { echo "That doesn't look like an API key."; exit 1; }
  # Late after 5 minutes without a visit, email after 5 more.
  SITE_PING_URL="$(make_check '{"name":"Site is up","slug":"site","timeout":300,"grace":300,"channels":"*","unique":["slug"]}')"
  BACKUP_PING_URL="$(make_check '{"name":"Nightly backup","slug":"backup","schedule":"30 20 * * *","tz":"UTC","grace":5400,"channels":"*","unique":["slug"]}')"
fi

env_value() { sed -n "s/^$1=//p" .env | head -1; }
WEB="$(docker compose exec -T backend printenv FRONTEND_URL </dev/null || env_value FRONTEND_URL)"
API="$(docker compose exec -T backend printenv PUBLIC_API_URL </dev/null || env_value PUBLIC_API_URL)"

sudo install -d -m 700 "$(dirname "$CONF")"
sudo tee "$CONF" >/dev/null <<EOF
R2_ACCOUNT_ID=$R2_ACCOUNT_ID
R2_BUCKET=$R2_BUCKET
AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY
RESTIC_REPOSITORY=$RESTIC_REPOSITORY
RESTIC_PASSWORD=$RESTIC_PASSWORD
BACKUP_DIR=$HOME/backups
SITE_WEB_URL=$WEB
SITE_API_URL=$API
SITE_PING_URL=$SITE_PING_URL
BACKUP_PING_URL=$BACKUP_PING_URL
EOF
sudo chmod 600 "$CONF"

for unit in weirling-backup.service weirling-backup.timer weirling-site-check.service weirling-site-check.timer; do
  sed -e "s|@DIR@|$DIR|g" -e "s|@USER@|$USER|g" "deploy/systemd/$unit" | sudo tee "/etc/systemd/system/$unit" >/dev/null
  sudo chmod 644 "/etc/systemd/system/$unit"
done
sudo systemctl daemon-reload
sudo systemctl enable --now weirling-backup.timer
[ -z "$SITE_PING_URL" ] || sudo systemctl enable --now weirling-site-check.timer

cat <<EOF

Save these in your password manager now. Without the password, nobody can
open the backups, including you.

  Repository:        $RESTIC_REPOSITORY
  Recovery password: $RESTIC_PASSWORD

EOF
read -r -p "Press Enter once they are saved; the first backup then runs. "
sudo systemctl start weirling-backup.service \
  && echo "First backup sent and verified. The next runs every night at 20:30 UTC." \
  || { echo "The first backup failed:"; sudo journalctl -u weirling-backup.service -n 20 --no-pager; exit 1; }

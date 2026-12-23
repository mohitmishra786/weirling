#!/usr/bin/env bash
# Nightly backup with an encrypted copy off this server.
#
# Takes a local backup (scripts/backup.sh), sends it to the restic repository
# (encrypted here, before it leaves), reads it back and compares checksums,
# then drops old copies: 14 daily and 4 weekly are kept. On the first day of
# the month, or with DRILL=1, the copy is also restored into a scratch database.
#
# Settings come from /etc/weirling/offsite.env (see scripts/setup_offsite.sh);
# deploy/systemd/weirling-backup.timer runs it.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
: "${RESTIC_REPOSITORY:?not set; run scripts/setup_offsite.sh}" "${RESTIC_PASSWORD:?not set}"
BACKUP_DIR="${BACKUP_DIR:-$HOME/backups}"

report() {  # report "" | /start | /fail
  [ -n "${BACKUP_PING_URL:-}" ] || return 0
  curl -fsS -m 10 --retry 3 -o /dev/null "$BACKUP_PING_URL$1" || true
}
WORK="$(mktemp -d)"
finish() {
  local code=$?
  rm -rf "$WORK"
  [ "$code" = 0 ] || report /fail
}
trap finish EXIT
report /start

./scripts/backup.sh "$BACKUP_DIR"
ARCHIVE="$(find "$BACKUP_DIR" -maxdepth 1 -name 'readprism-*.tar.gz' -type f | sort | tail -1)"
ARCHIVE="$(realpath "$ARCHIVE")"

restic unlock --quiet  # only locks left by a run that died
restic backup --quiet --host weirling --tag weirling "$ARCHIVE"

COPY="$WORK/$(basename "$ARCHIVE")"
restic dump --host weirling --tag weirling latest "$ARCHIVE" > "$COPY"
cmp "$ARCHIVE" "$COPY" || { echo "The off-site copy does not match the backup."; exit 1; }
echo "off-site copy verified: $(basename "$ARCHIVE")"

restic forget --quiet --host weirling --tag weirling --group-by host \
  --keep-daily 14 --keep-weekly 4 --prune
restic check --quiet

if [ "$(date -u +%d)" = 01 ] || [ "${DRILL:-0}" = 1 ]; then
  ./scripts/restore_drill.sh "$COPY"
fi
report ""

#!/usr/bin/env bash
# Add or replace the AI keys on this server, then restart what uses them.
#
#   ./scripts/set_ai_keys.sh
#
# Asks for each key without showing it, tries it with one tiny request, and
# saves it to .env only if the provider accepts it. Enter keeps what is there.
# Order: Claude, then OpenAI, then Groq; each answers when the one before can't.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "No .env here. Run ./scripts/init_env.sh first."; exit 1; }

CLAUDE_MODEL=claude-haiku-5-5
OPENAI_MODEL_ID=gpt-6-luna
GROQ_MODEL=openai/gpt-oss-120b
changed=0

set_env() {  # set_env NAME VALUE. A failed write (a full disk) leaves .env as it was.
  local tmp
  tmp="$(mktemp .env.XXXXXX)" || exit 1
  NAME="$1" VALUE="$2" awk '
    index($0, ENVIRON["NAME"] "=") == 1 { if (!done) print ENVIRON["NAME"] "=" ENVIRON["VALUE"]; done = 1; next }
    { print }
    END { if (!done) print ENVIRON["NAME"] "=" ENVIRON["VALUE"] }' .env > "$tmp" \
    && mv "$tmp" .env || { rm -f "$tmp"; echo "Could not write .env. Nothing was changed."; exit 1; }
}

# try_key PROVIDER KEY: the key goes to curl on stdin, never on a command line.
try_key() {
  local url auth body reply code
  case "$1" in
    Claude)
      url=https://api.anthropic.com/v1/messages
      auth="header = \"x-api-key: $2\"
header = \"anthropic-version: 2023-06-01\""
      body="{\"model\":\"$CLAUDE_MODEL\",\"max_tokens\":64,\"messages\":[{\"role\":\"user\",\"content\":\"Reply OK\"}]}" ;;
    OpenAI)
      url=https://api.openai.com/v1/chat/completions
      auth="header = \"Authorization: Bearer $2\""
      body="{\"model\":\"$OPENAI_MODEL_ID\",\"max_completion_tokens\":64,\"messages\":[{\"role\":\"user\",\"content\":\"Reply OK\"}]}" ;;
    Groq)
      url=https://api.groq.com/openai/v1/chat/completions
      auth="header = \"Authorization: Bearer $2\""
      body="{\"model\":\"$GROQ_MODEL\",\"max_tokens\":64,\"messages\":[{\"role\":\"user\",\"content\":\"Reply OK\"}]}" ;;
  esac
  reply="$(printf '%s\n' "$auth" | curl -sS -m 40 -K - -H 'Content-Type: application/json' \
    -d "$body" -w '\n%{http_code}' "$url")" || { echo "  Could not reach $1."; return 1; }
  code="${reply##*$'\n'}"
  [ "$code" = 200 ] && return 0
  echo "  $1 refused it (HTTP $code):"
  # Providers may quote the key in the error.
  printf '%s\n' "${reply%$'\n'*}" | tr -d '\n' | KEY="$2" awk '
    { while ((i = index($0, ENVIRON["KEY"])) > 0) $0 = substr($0, 1, i - 1) "***" substr($0, i + length(ENVIRON["KEY"])); print "  " substr($0, 1, 300) }'
  return 1
}

ask() {  # ask PROVIDER ENV_NAME
  local key
  while true; do
    printf '%s API key (hidden; Enter to skip): ' "$1"
    IFS= read -rs key || true
    echo
    [ -n "$key" ] || { echo "  Skipped."; return 1; }
    if ! [[ "$key" =~ ^[A-Za-z0-9_-]{20,}$ ]]; then
      echo "  That doesn't look like a key. Try again."
      continue
    fi
    if try_key "$1" "$key"; then
      set_env "$2" "$key"
      echo "  Works. Saved."
      changed=1
      return 0
    fi
    echo "  Not saved. Try again, or press Enter to skip."
  done
}

ask Claude ANTHROPIC_API_KEY && set_env ANTHROPIC_MODEL "$CLAUDE_MODEL"
if ask OpenAI OPENAI_API_KEY; then
  set_env OPENAI_BASE_URL https://api.openai.com/v1
  set_env OPENAI_MODEL "$OPENAI_MODEL_ID"
  set_env OPENAI_FALLBACK_ENABLED true
fi
if ask Groq LLM_API_KEY; then
  set_env LLM_BASE_URL https://api.groq.com/openai/v1
  set_env LLM_MODEL_PRIMARY "$GROQ_MODEL"
  set_env LLM_MODEL_FAST "$GROQ_MODEL"
fi
[ "$changed" = 1 ] || { echo "Nothing changed."; exit 0; }
set_env LLM_ORDER claude,openai,llm

if ! docker compose ps --services --status running </dev/null | grep -qx backend; then
  echo "Saved. Restart Weirling to use the new keys."
  exit 0
fi
echo "Restarting the app (about a minute)..."
docker compose up -d --no-build --pull never --wait backend </dev/null
docker compose up -d --no-build --pull never --wait worker-scrape worker-embed worker-digest beat </dev/null
echo "Done. Model in use: $(docker compose exec -T backend python -c \
  'from app.config import get_settings; print(get_settings().llm_model_label)' </dev/null 2>/dev/null)"

#!/bin/bash
# Run Sayslip on a Mac without Docker.
#
#   scripts/run-mac.sh            the app on http://localhost:8000 (and https://<this Mac>:8443)
#   scripts/run-mac.sh --tunnel   also a public HTTPS address for phones, used by the QR codes
#
# Speech uses Chrome's own recognizer, which is fast and needs internet. If .env holds a
# SARVAM_API_KEY, Sarvam is used instead: it handles Hindi, Telugu and English mixed together.
# The tunnel needs cloudflared (brew install cloudflared) and no account.
set -euo pipefail
cd "$(dirname "$0")/.."

TUNNEL=0
case "${1:-}" in
  --tunnel) TUNNEL=1 ;;
  "") ;;
  *) echo "Usage: scripts/run-mac.sh [--tunnel]"; exit 2 ;;
esac

PY=""
for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$candidate" >/dev/null 2>&1 &&
     "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    PY="$candidate"
    break
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.10 or newer is needed. Install it with: brew install python@3.12"
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo "Creating .venv with $PY ..."
  "$PY" -m venv .venv
fi
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt

# Settings and keys from .env (never from .env.example, which is shared on GitHub).
if [ -f .env ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in ''|'#'*) continue ;; esac
    key="${line%%=*}"
    case "$key" in *[!A-Za-z0-9_]*|'') continue ;; esac
    if [ -z "${!key:-}" ]; then export "$line"; fi
  done < .env
fi
SARVAM_KEY="${SARVAM_API_KEY:-}"
case "$SARVAM_KEY" in
  ''|your-*) export SPEECH_PROVIDER=browser ;;
  *) export SPEECH_PROVIDER="${SPEECH_PROVIDER:-auto}" ;;
esac
case "$SPEECH_PROVIDER" in
  auto|sarvam) SPEECH_NAME="Sarvam (key from .env, needs internet)" ;;
  *) export SPEECH_PROVIDER=browser; SPEECH_NAME="Chrome's recognizer (needs internet)" ;;
esac
export DEMO_ROSTER_ONLY="${DEMO_ROSTER_ONLY:-1}"
export DATABASE_PATH="${DATABASE_PATH:-data/sayslip.db}"
mkdir -p "$(dirname "$DATABASE_PATH")"

TUNNEL_PID=""
cleanup() { if [ -n "$TUNNEL_PID" ]; then kill "$TUNNEL_PID" 2>/dev/null || true; fi; }
trap cleanup EXIT INT TERM

if [ "$TUNNEL" = 1 ]; then
  if ! command -v cloudflared >/dev/null 2>&1; then
    echo "The tunnel needs cloudflared. Install it with: brew install cloudflared"
    exit 1
  fi
  LOG="$(mktemp "${TMPDIR:-/tmp}/sayslip-tunnel.XXXXXX")"
  cloudflared tunnel --no-autoupdate --url http://localhost:8000 >"$LOG" 2>&1 &
  TUNNEL_PID=$!
  URL=""
  for _ in $(seq 1 40); do
    URL="$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG" | head -n 1 || true)"
    [ -n "$URL" ] && break
    sleep 1
  done
  if [ -z "$URL" ]; then
    echo "The tunnel did not start. Its log is in $LOG"
    exit 1
  fi
  export PUBLIC_URL="$URL"
fi

echo
echo "Sayslip is starting."
echo "  On this Mac, open in Chrome:  http://localhost:8000"
if [ -n "${PUBLIC_URL:-}" ]; then
  echo "  Phones use:                   $PUBLIC_URL   (QR codes point here)"
else
  echo "  Phones on the same Wi-Fi:     https://$(ipconfig getifaddr en0 2>/dev/null || echo '<this Mac>'):8443"
fi
echo "  Speech:                       $SPEECH_NAME"
echo "  Stop with Ctrl+C."
echo
.venv/bin/python -m app.serve

#!/usr/bin/env bash
# Friends call from home (docs/evals/call-kit.md): the whole app behind two temporary HTTPS links from
# Cloudflare (no account). Run it with nothing else on ports 8000–8002 and 8080; Ctrl-C stops everything,
# and the links stop working with it. Works with macOS's bash 3.2.
set -euo pipefail
cd "$(dirname "$0")/.."

command -v cloudflared >/dev/null || { echo "Install cloudflared first: brew install cloudflared" >&2; exit 1; }
for port in 8000 8001 8002 8080; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port $port is in use: stop your local servers first." >&2
    exit 1
  fi
done

LOGS=$(mktemp -d -t shopeasy-remote)
: >"$LOGS/cloudflared.yml"  # an empty config: ~/.cloudflared/config.yml (another tunnel) would answer 404 here
PIDS=""
set -m  # each background job gets its own process group, so cleanup stops its children too
cleanup() {
  for pid in $PIDS; do kill -- "-$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true  # the servers take a few seconds to shut down
  # the pages were built for the dead link: a later `npm start` or e2e run would call it (seen 2026-12-08)
  rm -rf frontend/.next
  echo "Stopped: the links no longer work. Logs: $LOGS"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

run() {  # run NAME COMMAND...: in the background, output in $LOGS/NAME.log
  local name=$1
  shift
  "$@" >"$LOGS/$name.log" 2>&1 &
  PIDS="$PIDS $!"
}

link_of() {  # the https link cloudflared prints for tunnel NAME
  local url
  for _ in $(seq 60); do
    url=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$LOGS/$1.log" | head -1 || true)
    if [ -n "$url" ]; then echo "$url"; return; fi
    sleep 1
  done
  echo "cloudflared gave no link: see $LOGS/$1.log" >&2
  exit 1
}

wait_for() {  # wait_for URL: until it answers
  for _ in $(seq 120); do
    # public links resolve through Cloudflare's DNS: the Mac would cache "no such name" from before the link existed
    if curl -fs -o /dev/null --doh-url https://1.1.1.1/dns-query "$1"; then return; fi
    sleep 1
  done
  echo "$1 did not start: see $LOGS" >&2
  exit 1
}

echo "Opening the two links…"
run tunnel-backend cloudflared tunnel --config "$LOGS/cloudflared.yml" --no-autoupdate --url http://127.0.0.1:8000
run tunnel-frontend cloudflared tunnel --config "$LOGS/cloudflared.yml" --no-autoupdate --url http://127.0.0.1:8080
BACKEND=$(link_of tunnel-backend)
FRONTEND=$(link_of tunnel-frontend)

echo "Starting the shop servers and the backend…"
run mcp-readonly uv run uvicorn --factory shopeasy.mcp_servers.readonly.server:create_app --port 8001
run mcp-readwrite uv run uvicorn --factory shopeasy.mcp_servers.readwrite.server:create_app --port 8002
run backend env SHOPEASY_ALLOWED_ORIGINS="$FRONTEND,http://127.0.0.1:8080" \
  uv run uvicorn shopeasy.api.app:app --port 8000

echo "Building the pages for $BACKEND (about a minute)…"
(cd frontend && NEXT_PUBLIC_BACKEND_URL="$BACKEND" npm run build >"$LOGS/frontend-build.log" 2>&1) ||
  { echo "Build failed: see $LOGS/frontend-build.log" >&2; exit 1; }
run frontend npm --prefix frontend start

wait_for http://127.0.0.1:8000/health
wait_for http://127.0.0.1:8080/call
wait_for "$BACKEND/health"
wait_for "$FRONTEND/call"

echo
echo "Ready. Send your friend this link:  $FRONTEND/call"
echo "Calls are recorded as usual; review them in http://127.0.0.1:8080/manager."
echo "Press Ctrl-C as soon as they finish."
sleep 2147483647 &  # `wait` lets Ctrl-C (or a kill) run the cleanup at once; a foreground sleep would delay it
PIDS="$PIDS $!"
wait $!

#!/bin/bash
# Desktop launcher for Financial Sentiment Pipeline.
# Starts local Postgres if needed, then the API, and opens the web UI.
set -euo pipefail

PROJECT="/Users/badremhiouah/Desktop/Financial news Trade"
HOST="127.0.0.1"
PORT="8000"
# Analyze page hosts backtest / optimise; Enrich remains linked from the nav.
# Cache-buster query forces Safari/Chrome to re-fetch HTML after UI edits.
URL="http://${HOST}:${PORT}/analysis.html?v=$(date +%s)"

cd "$PROJECT"

# Prefer the project virtualenv; fall back to PATH.
if [[ -x "$PROJECT/.venv/bin/python" ]]; then
  PYTHON="$PROJECT/.venv/bin/python"
  FS="$PROJECT/.venv/bin/financial-sentiment"
else
  PYTHON="$(command -v python3)"
  FS=""
fi

echo "══════════════════════════════════════════════════"
echo "  Financial Sentiment Pipeline"
echo "  Project: $PROJECT"
echo "══════════════════════════════════════════════════"
echo

# Ensure local Postgres is up when using the bundled pgserver.
if [[ -x "$PYTHON" ]]; then
  echo "→ Checking PostgreSQL…"
  if "$PYTHON" "$PROJECT/scripts/pg_server.py" status >/dev/null 2>&1; then
    echo "  PostgreSQL is already running."
  else
    echo "  Starting bundled PostgreSQL…"
    "$PYTHON" "$PROJECT/scripts/pg_server.py" start || {
      echo
      echo "WARNING: could not start bundled PostgreSQL."
      echo "Set DATABASE_URL in .env, or start Docker Compose yourself."
      echo
    }
  fi
fi

# Free the port if a previous server is still bound.
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "→ Port $PORT is busy; stopping the previous process…"
  PIDS=$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t || true)
  if [[ -n "${PIDS:-}" ]]; then
    kill $PIDS 2>/dev/null || true
    sleep 1
  fi
fi

echo "→ Starting API on $URL"
echo "  (logs below — press Ctrl+C to stop)"
echo

# Open the browser once the health endpoint answers.
(
  for _ in $(seq 1 60); do
    if curl -fsS "http://${HOST}:${PORT}/pipeline/status" >/dev/null 2>&1; then
      open "$URL"
      exit 0
    fi
    sleep 1
  done
  echo "NOTE: server did not become ready in time; open $URL manually."
) &

cleanup() {
  echo
  echo "Stopping API…"
}
trap cleanup EXIT INT TERM

if [[ -x "$FS" ]]; then
  exec "$FS" serve --host "$HOST" --port "$PORT"
else
  exec "$PYTHON" "$PROJECT/scripts/run_api.py" --host "$HOST" --port "$PORT"
fi

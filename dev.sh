#!/usr/bin/env bash
# Start both backend and frontend dev servers.
# Usage: ./dev.sh        (start both)
#        ./dev.sh stop   (kill both)

ROOT="$(cd "$(dirname "$0")" && pwd)"
PIDFILE="$ROOT/.dev.pids"

stop() {
  if [ -f "$PIDFILE" ]; then
    while read -r pid; do
      kill "$pid" 2>/dev/null
    done < "$PIDFILE"
    rm -f "$PIDFILE"
    echo "Stopped."
  else
    echo "Nothing running."
  fi
}

start() {
  stop 2>/dev/null

  # Backend
  cd "$ROOT/backend"
  source venv/bin/activate
  uvicorn app.main:app --reload --port 8000 &
  echo $! >> "$PIDFILE"

  # Frontend
  cd "$ROOT/frontend"
  npx vite --port 5173 &
  echo $! >> "$PIDFILE"

  echo "Backend  → http://localhost:8000"
  echo "Frontend → http://localhost:5173"
  echo "Press Ctrl+C to stop both."

  trap stop EXIT INT TERM
  wait
}

case "${1:-start}" in
  stop) stop ;;
  *)    start ;;
esac

#!/bin/bash
# One-click demo start. Double-click this file in Finder (or run ./start_demo.command):
#   1. starts the call console on http://localhost:8765 (unless it is already running),
#   2. opens it in Chrome,
#   3. keeps the Mac awake, and
#   4. prints the phone link and its QR code (phone_link.sh): scan it, tap "Ready to take calls".
# Close this window (or press Ctrl+C) to stop everything it started.
cd "$(dirname "$0")" || exit 1
PORT=8765
mkdir -p outputs
if curl -s -o /dev/null "http://localhost:$PORT/api/meta"; then
  echo "The console is already running on http://localhost:$PORT"
else
  echo "Starting the console on http://localhost:$PORT …"
  PYTHONWARNINGS=ignore .venv/bin/uvicorn app.server:app --port "$PORT" > outputs/server.log 2>&1 &
  SERVER=$!
  trap 'kill $SERVER 2>/dev/null' EXIT
  for _ in $(seq 1 60); do curl -s -o /dev/null "http://localhost:$PORT/api/meta" && break; sleep 0.5; done
  curl -s -o /dev/null "http://localhost:$PORT/api/meta" || { echo "The console did not start. See outputs/server.log"; exit 1; }
fi
caffeinate -dims -w $$ &          # no sleep while this window is open: sleep would drop the phone link
open -a "Google Chrome" "http://localhost:$PORT" 2>/dev/null || open "http://localhost:$PORT"
./phone_link.sh "$PORT"

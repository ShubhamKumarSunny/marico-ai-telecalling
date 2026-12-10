#!/bin/bash
# Gives a mobile phone a secure link to the running console, so the phone can be the retailer's handset (/phone).
# A phone browser allows the microphone only on https://, so this opens a free Cloudflare quick tunnel to the local
# server (no account needed). The link changes each time; it works while this window stays open.
#
#   ./phone_link.sh            # console on port 8765
#   ./phone_link.sh 8766       # another port
#
# Needs: brew install cloudflared   (qrencode is optional: brew install qrencode, prints a QR code to scan)
PORT="${1:-8765}"
command -v cloudflared >/dev/null || { echo "Install the tunnel first: brew install cloudflared"; exit 1; }
curl -s -o /dev/null "http://localhost:$PORT/api/meta" || { echo "Nothing is running on port $PORT. Start the console first."; exit 1; }
LOG=$(mktemp)
cloudflared tunnel --no-autoupdate --url "http://localhost:$PORT" >"$LOG" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null; rm -f "$LOG"' EXIT
URL=""
for _ in $(seq 1 60); do
  URL=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$LOG" | head -1)
  [ -n "$URL" ] && break
  sleep 0.5
done
[ -z "$URL" ] && { echo "The tunnel did not start:"; cat "$LOG"; exit 1; }
echo
echo "  On the mobile, open:   $URL/phone"
echo
command -v qrencode >/dev/null && qrencode -t ansiutf8 -m 2 "$URL/phone"
echo "  Tap 'Ready to take calls' on the phone, then use '📱 Ring phone' in the console."
echo "  Keep this window open during the demo. Ctrl+C closes the link."
wait $PID

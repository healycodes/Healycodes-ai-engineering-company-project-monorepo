#!/bin/sh
# Starts the website (3000) and the backoffice (3001) and stops the container if either one stops.
#   UI_MODE=development (default): next dev with hot reloading
#   UI_MODE=production: next build once, then next start (used on the VPS, see docker-compose.prod.yml)
set -e

run() {
  if [ "${UI_MODE:-development}" = "production" ]; then
    npm run build && npm run start -- --hostname 0.0.0.0
  else
    npm run dev -- --hostname 0.0.0.0
  fi
}

(cd /repo/uis/website && run) &
WEBSITE=$!
(cd /repo/uis/backoffice && run) &
BACKOFFICE=$!

echo "UI mode: ${UI_MODE:-development}. Website on port 3000, backoffice on port 3001."

trap 'kill $WEBSITE $BACKOFFICE 2>/dev/null' INT TERM
# Exit as soon as one app exits, so Docker shows the failure instead of a half-working container.
while kill -0 $WEBSITE 2>/dev/null && kill -0 $BACKOFFICE 2>/dev/null; do sleep 2; done
kill $WEBSITE $BACKOFFICE 2>/dev/null || true
exit 1

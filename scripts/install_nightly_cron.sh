#!/bin/sh
# Adds the nightly job to this user's crontab. Safe to run again: it replaces its own line and keeps the rest.
#   scripts/install_nightly_cron.sh            install
#   scripts/install_nightly_cron.sh --remove   remove
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
MARK="# nexova: nightly_export"
others=$(crontab -l 2>/dev/null | grep -vF "$MARK" || true)

if [ "${1:-}" = "--remove" ]; then
  printf '%s\n' "$others" | crontab -
  echo "Removed."
  exit 0
fi

UV=$(command -v uv) || { echo "uv is not installed: https://docs.astral.sh/uv/" >&2; exit 1; }
mkdir -p "$ROOT/scripts/logs"
line=$(grep -v '^#' "$ROOT/scripts/nightly_export.cron" | sed -e "s|@ROOT@|$ROOT|g" -e "s|@UV@|$UV|g")
printf '%s\n%s %s\n' "$others" "$line" "$MARK" | sed '/^$/d' | crontab -
echo "Installed:"
crontab -l | grep -F "$MARK"

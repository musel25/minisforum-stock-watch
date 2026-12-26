#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
state_dir="$HOME/.local/state/minisforum-stock-watch"
mkdir -p "$state_dir"

# Keep the TGV bot token in its existing private file. The recipient is separate.
set -a
# shellcheck source=/dev/null
. "$HOME/.config/tgvmax-watch/secrets.env"
# shellcheck source=/dev/null
. "$HOME/.config/minisforum-stock-watch/config.env"
set +a
export MINISFORUM_TELEGRAM_TOKEN="${TGVMAX_TELEGRAM_TOKEN:?}"

exec 9>"$state_dir/lock"
flock -n 9 || exit 0
"$HOME/.local/bin/uv" run --locked minisforum-stock-watch >> "$state_dir/cron.log" 2>&1
date -u +%s > "$state_dir/.last-success.$$"
mv "$state_dir/.last-success.$$" "$state_dir/last-success.txt"

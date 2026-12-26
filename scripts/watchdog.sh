#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
state_dir="$HOME/.local/state/minisforum-stock-watch"
mkdir -p "$state_dir"

set -a
# shellcheck source=/dev/null
. "$HOME/.config/tgvmax-watch/secrets.env"
# shellcheck source=/dev/null
. "$HOME/.config/minisforum-stock-watch/config.env"
set +a

python3 src/minisforum_stock_watch/watchdog.py >> "$state_dir/watchdog.log" 2>&1

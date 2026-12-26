# MINISFORUM stock watch

Checks the refurbished MINISFORUM Mini Work Stations collection and sends Telegram restock alerts.

The monitor checks every listed product variant in the Mini Work Stations collection. It sends one Telegram message with a direct product link when each variant changes from out of stock to in stock. It also detects newly listed products. It does not purchase products.

The VPS runs Chromium to read the shop's collection JSON. Direct command line HTTP requests returned HTTP 429 during setup. The browser request returned HTTP 200. The job runs every 10 minutes and keeps its last confirmed available variant IDs on disk. Failed checks do not change the stock state. A failed Telegram delivery is retried on the next check.

Each successful check updates `last-success.txt`. A separate systemd user timer checks that timestamp every five minutes. It sends one Telegram warning if no stock check succeeds for 30 minutes. A later successful check resets the warning. This warning cannot be sent if the VPS or Telegram itself is unavailable.

## VPS setup

The VPS uses the existing `@gusviado_bot` token in `~/.config/tgvmax-watch/secrets.env`. Create `~/.config/minisforum-stock-watch/config.env` with one line:

```sh
MINISFORUM_TELEGRAM_CHAT_ID=<your private chat ID>
```

Set that file to mode `600`. Install Python dependencies and Chromium:

```sh
uv sync --locked
uv run playwright install chromium
```

Run one check, then schedule it with cron:

```sh
bash scripts/cron.sh
crontab -e
```

```cron
*/10 * * * * /home/ubuntu/minisforum-stock-watch/scripts/cron.sh
```

Install the independent health timer. The VPS user must have systemd lingering enabled so the timer stays active after logout.

```sh
mkdir -p ~/.config/systemd/user
ln -s /home/ubuntu/minisforum-stock-watch/deploy/minisforum-stock-watchdog.service ~/.config/systemd/user/
ln -s /home/ubuntu/minisforum-stock-watch/deploy/minisforum-stock-watchdog.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now minisforum-stock-watchdog.timer
```

Check `~/.local/state/minisforum-stock-watch/state.json` for the last confirmed availability. Check `cron.log` and `watchdog.log` in the same directory for failures. Do not use the JSON stock state as proof that the latest check succeeded; use `last-success.txt` and the logs for that.

## Development

```sh
uv sync --locked
uv run pytest -q
```

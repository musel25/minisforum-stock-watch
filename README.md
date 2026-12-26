# MINISFORUM stock watch

Checks the refurbished MINISFORUM Mini Work Stations collection and sends Telegram restock alerts.

The monitor checks every listed product variant in the Mini Work Stations collection. It sends one Telegram message with a direct product link when each variant changes from out of stock to in stock. It also detects newly listed products. It does not purchase products.

The VPS runs Chromium to read the shop's collection JSON. Direct command line HTTP requests returned HTTP 429 during setup. The browser request returned HTTP 200. The job runs every 10 minutes and keeps its last confirmed available variant IDs on disk. Failed checks do not change the state. A failed Telegram delivery is retried on the next check.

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

Check `~/.local/state/minisforum-stock-watch/state.json` for the last confirmed availability. Check `~/.local/state/minisforum-stock-watch/cron.log` for failures. Do not use the JSON state as proof that the latest check succeeded; use the cron log for that.

## Development

```sh
uv sync --locked
uv run pytest -q
```

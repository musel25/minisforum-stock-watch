"""Run one stock check for cron."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .monitor import StockItem, fetch_collection, run_check


def send_telegram(item: StockItem) -> bool:
    token = os.environ["MINISFORUM_TELEGRAM_TOKEN"]
    chat_id = os.environ["MINISFORUM_TELEGRAM_CHAT_ID"]
    price = f"${item.price_cents / 100:,.2f}"
    message = f"Work station in stock: {item.product_title}\n{item.variant_title}\nPrice: {price}\n{item.url}"
    request = Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=urlencode({"chat_id": chat_id, "text": message}).encode(),
    )
    try:
        with urlopen(request, timeout=20) as response:
            return bool(json.load(response).get("ok"))
    except (HTTPError, URLError, ValueError) as exc:
        print(f"Telegram delivery failed: {type(exc).__name__}", file=sys.stderr)
        return False


def main() -> int:
    if not os.environ.get("MINISFORUM_TELEGRAM_TOKEN") or not os.environ.get(
        "MINISFORUM_TELEGRAM_CHAT_ID"
    ):
        print("Telegram token or chat ID is not configured", file=sys.stderr)
        return 1
    state_path = Path(
        os.environ.get(
            "MINISFORUM_STATE_PATH",
            str(Path.home() / ".local/state/minisforum-stock-watch/state.json"),
        )
    )
    try:
        result = run_check(fetch_collection, send_telegram, state_path)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Stock check failed: {exc}", file=sys.stderr)
        return 1
    print(result)
    return 1 if result == "alert_failed" else 0

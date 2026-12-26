"""Read one Shopify variant and alert on a stock transition."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from playwright.sync_api import sync_playwright

VARIANT_ID = 53650666946849
PRODUCT_JSON_URL = "https://refurbished.minisforum.com/products/minisforum-ms-s1-max-mini-pc.js"
PRODUCT_URL = (
    "https://refurbished.minisforum.com/products/minisforum-ms-s1-max-mini-pc"
    f"?variant={VARIANT_ID}"
)


@dataclass(frozen=True)
class StockStatus:
    available: bool
    price_cents: int


def parse_product(raw: str) -> StockStatus:
    product = json.loads(raw)
    variants = product["variants"]
    variant = next((v for v in variants if v.get("id") == VARIANT_ID), None)
    if variant is None:
        raise ValueError("target variant is missing from product data")
    title = variant.get("title", "")
    if "128GB RAM (No SSD/OS)" not in title or not title.endswith("/ US"):
        raise ValueError("target variant description changed")
    available = variant.get("available")
    price = variant.get("price")
    if not isinstance(available, bool) or not isinstance(price, int):
        raise ValueError("target variant has invalid availability or price")
    return StockStatus(available=available, price_cents=price)


def fetch_product() -> str:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            response = page.goto(PRODUCT_JSON_URL, wait_until="domcontentloaded", timeout=20_000)
            if response is None or response.status != 200:
                status = response.status if response else "no response"
                raise RuntimeError(f"stock endpoint returned {status}")
            return page.locator("body").inner_text()
        finally:
            browser.close()


def _write_state(path: Path, available: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps({"available": available}) + "\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def run_check(
    fetch: Callable[[], str],
    notify: Callable[[StockStatus], bool],
    state_path: Path,
) -> str:
    status = parse_product(fetch())
    previous = json.loads(state_path.read_text())["available"] if state_path.exists() else None
    if not status.available:
        _write_state(state_path, False)
        return "out_of_stock"
    if previous is True:
        return "in_stock_already_notified"
    if not notify(status):
        return "alert_failed"
    _write_state(state_path, True)
    return "alert_sent"

"""Read collection stock and alert on newly available variants."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable

from playwright.sync_api import sync_playwright

VARIANT_ID = 53650666946849
COLLECTION_JSON_URL = "https://refurbished.minisforum.com/collections/work-stations/products.json?limit=250"
SHOP_URL = "https://refurbished.minisforum.com"


@dataclass(frozen=True)
class StockItem:
    variant_id: int
    product_title: str
    variant_title: str
    price_cents: int
    handle: str

    @property
    def url(self) -> str:
        return f"{SHOP_URL}/products/{self.handle}?variant={self.variant_id}"


def _price_cents(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str):
        try:
            cents = Decimal(value) * 100
        except InvalidOperation as exc:
            raise ValueError("collection variant price is invalid") from exc
        if cents.is_finite() and cents >= 0 and cents == cents.to_integral_value():
            return int(cents)
    raise ValueError("collection variant price is invalid")


def parse_collection(raw: str) -> list[StockItem]:
    data = json.loads(raw)
    products = data.get("products") if isinstance(data, dict) else None
    if not isinstance(products, list) or not products:
        raise ValueError("collection is empty or invalid")
    available_items = []
    for product in products:
        if not isinstance(product, dict):
            raise ValueError("collection product is invalid")
        handle = product.get("handle")
        title = product.get("title")
        variants = product.get("variants")
        if not isinstance(handle, str) or not handle or not isinstance(title, str) or not isinstance(variants, list):
            raise ValueError("collection product is invalid")
        for variant in variants:
            if not isinstance(variant, dict):
                raise ValueError("collection variant is invalid")
            variant_id = variant.get("id")
            variant_title = variant.get("title")
            available = variant.get("available")
            price = variant.get("price")
            if not isinstance(variant_id, int) or not isinstance(variant_title, str):
                raise ValueError("collection variant is invalid")
            if not isinstance(available, bool):
                raise ValueError("collection variant availability is invalid")
            if available:
                available_items.append(StockItem(variant_id, title, variant_title, _price_cents(price), handle))
    return available_items


def fetch_collection() -> str:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            response = page.goto(COLLECTION_JSON_URL, wait_until="domcontentloaded", timeout=20_000)
            if response is None or response.status != 200:
                status = response.status if response else "no response"
                raise RuntimeError(f"stock endpoint returned {status}")
            return page.locator("body").inner_text()
        finally:
            browser.close()


def _write_state(path: Path, available_ids: set[int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps({"available_ids": sorted(available_ids)}) + "\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _previous_ids(path: Path) -> set[int]:
    if not path.exists():
        return set()
    state = json.loads(path.read_text())
    if "available_ids" not in state and "available" in state:
        return {VARIANT_ID} if state["available"] is True else set()
    values = state.get("available_ids")
    if not isinstance(values, list) or any(not isinstance(value, int) for value in values):
        raise ValueError("stock state is invalid")
    return set(values)


def run_check(
    fetch: Callable[[], str],
    notify: Callable[[StockItem], bool],
    state_path: Path,
) -> str:
    items = parse_collection(fetch())
    current_ids = {item.variant_id for item in items}
    previous_ids = _previous_ids(state_path)
    confirmed_ids = previous_ids & current_ids
    _write_state(state_path, confirmed_ids)
    new_items = [item for item in items if item.variant_id not in previous_ids]
    for item in new_items:
        if not notify(item):
            return "alert_failed"
        confirmed_ids.add(item.variant_id)
        _write_state(state_path, confirmed_ids)
    if new_items:
        return "alert_sent"
    return "in_stock_already_notified" if items else "out_of_stock"

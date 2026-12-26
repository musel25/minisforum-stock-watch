import json

import pytest

from minisforum_stock_watch.monitor import parse_product, run_check


VARIANT_ID = 53650666946849


def product(available: bool, variant_id: int = VARIANT_ID) -> str:
    return json.dumps(
        {
            "variants": [
                {
                    "id": variant_id,
                    "available": available,
                    "title": "AMD Ryzen AI Max+ 395 / 128GB RAM (No SSD/OS) / US",
                    "price": 289900,
                }
            ]
        }
    )


def test_parse_exact_variant() -> None:
    status = parse_product(product(False))
    assert status.available is False
    assert status.price_cents == 289900


def test_reject_missing_variant() -> None:
    with pytest.raises(ValueError, match="target variant"):
        parse_product(product(True, variant_id=123))


def test_alert_only_on_out_to_in_transition(tmp_path) -> None:
    state = tmp_path / "state.json"
    sent = []

    def notify(status) -> bool:
        sent.append(status)
        return True

    assert run_check(lambda: product(False), notify, state) == "out_of_stock"
    assert run_check(lambda: product(True), notify, state) == "alert_sent"
    assert run_check(lambda: product(True), notify, state) == "in_stock_already_notified"
    assert len(sent) == 1
    assert json.loads(state.read_text())["available"] is True


def test_failed_delivery_retries_without_losing_transition(tmp_path) -> None:
    state = tmp_path / "state.json"
    run_check(lambda: product(False), lambda _: True, state)

    assert run_check(lambda: product(True), lambda _: False, state) == "alert_failed"
    assert json.loads(state.read_text())["available"] is False
    assert run_check(lambda: product(True), lambda _: True, state) == "alert_sent"


def test_failed_fetch_does_not_change_state(tmp_path) -> None:
    state = tmp_path / "state.json"
    run_check(lambda: product(False), lambda _: True, state)

    def fail() -> str:
        raise RuntimeError("HTTP 429")

    with pytest.raises(RuntimeError, match="429"):
        run_check(fail, lambda _: True, state)
    assert json.loads(state.read_text())["available"] is False


def test_first_successful_check_alerts_if_available(tmp_path) -> None:
    sent = []
    assert run_check(lambda: product(True), lambda status: sent.append(status) or True, tmp_path / "state.json") == "alert_sent"
    assert len(sent) == 1

import json

import pytest

from minisforum_stock_watch.monitor import parse_collection, run_check


def collection(available_ids: set[int]) -> str:
    return json.dumps(
        {
            "products": [
                {
                    "handle": "first-workstation",
                    "title": "First workstation",
                    "variants": [
                        {"id": 101, "title": "US / 128GB", "available": 101 in available_ids, "price": "2899.00"},
                        {"id": 102, "title": "EU / 128GB", "available": 102 in available_ids, "price": 289900},
                    ],
                },
                {
                    "handle": "second-workstation",
                    "title": "Second workstation",
                    "variants": [
                        {"id": 201, "title": "Base model", "available": 201 in available_ids, "price": 99900}
                    ],
                },
            ]
        }
    )


def test_parse_all_available_variants_with_direct_links() -> None:
    items = parse_collection(collection({102, 201}))
    assert [item.variant_id for item in items] == [102, 201]
    assert items[0].product_title == "First workstation"
    assert items[0].variant_title == "EU / 128GB"
    assert items[0].url == "https://refurbished.minisforum.com/products/first-workstation?variant=102"
    assert items[1].price_cents == 99900


def test_reject_empty_or_invalid_collection() -> None:
    with pytest.raises(ValueError, match="empty"):
        parse_collection('{"products": []}')
    with pytest.raises(ValueError, match="availability"):
        parse_collection(collection(set()).replace('"available": false', '"available": "no"', 1))


def test_alert_each_newly_available_variant_once(tmp_path) -> None:
    state = tmp_path / "state.json"
    sent = []

    def notify(item) -> bool:
        sent.append(item.variant_id)
        return True

    assert run_check(lambda: collection(set()), notify, state) == "out_of_stock"
    assert run_check(lambda: collection({101}), notify, state) == "alert_sent"
    assert run_check(lambda: collection({101}), notify, state) == "in_stock_already_notified"
    assert run_check(lambda: collection({101, 201}), notify, state) == "alert_sent"
    assert run_check(lambda: collection({201}), notify, state) == "in_stock_already_notified"
    assert run_check(lambda: collection({101, 201}), notify, state) == "alert_sent"
    assert sent == [101, 201, 101]
    assert json.loads(state.read_text())["available_ids"] == [101, 201]


def test_failed_delivery_retries_only_undelivered_variants(tmp_path) -> None:
    state = tmp_path / "state.json"
    sent = []

    def notify(item) -> bool:
        sent.append(item.variant_id)
        return item.variant_id != 201

    assert run_check(lambda: collection({101, 201}), notify, state) == "alert_failed"
    assert json.loads(state.read_text())["available_ids"] == [101]
    assert run_check(lambda: collection({101, 201}), lambda item: sent.append(item.variant_id) or True, state) == "alert_sent"
    assert sent == [101, 201, 201]


def test_failed_fetch_does_not_change_state(tmp_path) -> None:
    state = tmp_path / "state.json"
    run_check(lambda: collection(set()), lambda _: True, state)

    def fail() -> str:
        raise RuntimeError("HTTP 429")

    with pytest.raises(RuntimeError, match="429"):
        run_check(fail, lambda _: True, state)
    assert json.loads(state.read_text())["available_ids"] == []


def test_old_single_variant_state_is_replaced(tmp_path) -> None:
    state = tmp_path / "state.json"
    state.write_text('{"available": false}')
    assert run_check(lambda: collection(set()), lambda _: True, state) == "out_of_stock"
    assert json.loads(state.read_text())["available_ids"] == []

import io
from urllib.parse import parse_qs

from minisforum_stock_watch import cli
from minisforum_stock_watch.monitor import StockItem


def test_telegram_message_has_variant_link_and_price(monkeypatch) -> None:
    monkeypatch.setenv("MINISFORUM_TELEGRAM_TOKEN", "test-token")
    monkeypatch.setenv("MINISFORUM_TELEGRAM_CHAT_ID", "123")
    captured = {}

    def fake_urlopen(request, timeout):
        captured.update(parse_qs(request.data.decode()))
        return io.BytesIO(b'{"ok":true}')

    monkeypatch.setattr(cli, "urlopen", fake_urlopen)
    item = StockItem(101, "First workstation", "US / 128GB", 289900, "first-workstation")

    assert cli.send_telegram(item) is True
    assert captured["chat_id"] == ["123"]
    assert "$2,899.00" in captured["text"][0]
    assert "first-workstation?variant=101" in captured["text"][0]

from minisforum_stock_watch.watchdog import check_health


def test_warns_once_after_three_missed_checks(tmp_path) -> None:
    heartbeat = tmp_path / "last-success.txt"
    marker = tmp_path / "health-warning.txt"
    heartbeat.write_text("1000\n")
    messages = []

    def send(message: str) -> bool:
        messages.append(message)
        return True

    assert check_health(heartbeat, marker, 2799, send) == "healthy"
    assert check_health(heartbeat, marker, 2800, send) == "warning_sent"
    assert check_health(heartbeat, marker, 3400, send) == "warning_already_sent"
    assert len(messages) == 1
    assert "stock checks have not succeeded" in messages[0]

    heartbeat.write_text("3500\n")
    assert check_health(heartbeat, marker, 3501, send) == "healthy"
    assert check_health(heartbeat, marker, 5300, send) == "warning_sent"
    assert len(messages) == 2


def test_retries_health_warning_if_telegram_fails(tmp_path) -> None:
    heartbeat = tmp_path / "last-success.txt"
    marker = tmp_path / "health-warning.txt"
    heartbeat.write_text("1000\n")

    assert check_health(heartbeat, marker, 2800, lambda _: False) == "warning_failed"
    assert not marker.exists()
    assert check_health(heartbeat, marker, 2801, lambda _: True) == "warning_sent"


def test_missing_heartbeat_sends_warning(tmp_path) -> None:
    messages = []
    assert check_health(tmp_path / "missing", tmp_path / "marker", 1000, lambda m: messages.append(m) or True) == "warning_sent"
    assert "no successful check" in messages[0]

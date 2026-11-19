from app.tasks import db_check, nightly_heartbeat, ping


def test_ping():
    assert ping() == "pong"


def test_db_check():
    assert db_check()["db"] == "ok"


def test_nightly_heartbeat():
    assert nightly_heartbeat() == "ok"
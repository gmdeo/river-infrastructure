from river_worker.app import ping


def test_ping_task():
    assert ping() == "pong"

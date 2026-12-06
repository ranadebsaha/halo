def test_health_reports_mock_mode_on(client):
    body = client.get("/api/health").json()
    assert body == {"status": "ok", "mock": True}


def test_health_reports_mock_mode_off(real_mode_client):
    body = real_mode_client.get("/api/health").json()
    assert body == {"status": "ok", "mock": False}

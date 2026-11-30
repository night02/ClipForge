def test_live_platforms(client):
    r = client.get("/api/live/platforms")
    assert r.status_code == 200
    data = r.json()
    assert "platforms" in data
    assert len(data["platforms"]) >= 3


def test_list_live_sessions(client):
    r = client.get("/api/live/sessions")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_get_live_session_not_found(client):
    r = client.get("/api/live/99999")
    assert r.status_code == 404


def test_delete_live_session_not_found(client):
    r = client.delete("/api/live/99999")
    assert r.status_code == 404


def test_start_live_invalid_url(client):
    r = client.post("/api/live/start", json={
        "name": "Test",
        "source_url": "not-a-url",
    })
    assert r.status_code == 400


def test_start_live_requires_name(client):
    r = client.post("/api/live/start", json={
        "name": "",
        "source_url": "https://twitch.tv/test",
    })
    assert r.status_code == 422


def test_stop_live_not_found(client):
    r = client.post("/api/live/99999/stop")
    assert r.status_code == 404


def test_export_live_clip_not_found(client):
    r = client.post("/api/live/99999/export-clip", json={"start_sec": 0, "end_sec": 10})
    assert r.status_code == 404


def test_capture_stats_endpoint(client):
    r = client.get("/api/live/capture-stats")
    assert r.status_code == 200
    data = r.json()
    assert "active_count" in data
    assert "max_concurrent" in data
    assert "sessions" in data


def test_active_sessions_endpoint(client):
    r = client.get("/api/live/active")
    assert r.status_code == 200
    assert isinstance(r.json(), list)

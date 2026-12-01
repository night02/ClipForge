"""Whats-new and crash-reports endpoints (professional quality batch)."""
from __future__ import annotations


def test_whats_new_returns_entries(client):
    r = client.get("/api/system/whats-new")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data.get("entries"), list)
    if data["entries"]:
        first = data["entries"][0]
        assert first.get("version")
        assert isinstance(first.get("body"), str)


def test_crash_reports_endpoints(client):
    assert client.get("/api/system/crash-reports").status_code == 200
    assert isinstance(client.get("/api/system/crash-reports").json()["reports"], list)
    assert client.get("/api/system/crash-reports/../../secret.json").status_code in (400, 404)
    assert client.delete("/api/system/crash-reports").status_code == 200

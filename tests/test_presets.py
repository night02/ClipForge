import pytest


def test_presets_crud(client):
    # Create
    r = client.post("/api/presets", json={"name": "Viral amarelo", "subtitle_style": "viral", "aspect": "9:16", "resolution": "1080p"})
    assert r.status_code == 201
    pid = r.json()["id"]
    assert r.json()["name"] == "Viral amarelo"
    # List
    r2 = client.get("/api/presets")
    assert r2.status_code == 200
    assert any(p["id"] == pid for p in r2.json())
    # Delete
    r3 = client.delete(f"/api/presets/{pid}")
    assert r3.status_code == 200
    r4 = client.get("/api/presets")
    assert not any(p["id"] == pid for p in r4.json())


def test_preset_requires_name(client):
    r = client.post("/api/presets", json={"name": "   "})
    assert r.status_code == 400

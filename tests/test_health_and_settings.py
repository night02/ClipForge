def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "ffmpeg" in data
    assert "storage_dir" in data


def test_ai_settings_masking(client):
    payload = {
        "provider": "openai-compatible",
        "base_url": "https://example.test/v1",
        "api_key": "secret-key-123",
        "model": "gpt-test",
        "temperature": 0.2,
        "max_tokens": 1000,
        "timeout": 60,
        "fallback_model": "",
    }
    r = client.put("/api/settings/ai", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["has_api_key"] is True
    assert "api_key" not in data
    assert data["model"] == "gpt-test"

    r2 = client.get("/api/settings/ai")
    assert r2.status_code == 200
    data2 = r2.json()
    assert data2["has_api_key"] is True
    assert "secret-key-123" not in str(data2)

def test_ai_models_requires_configuration(client):
    # Fresh DB has no AI provider configured -> actionable 400, not a crash.
    r = client.get("/api/settings/ai/models")
    assert r.status_code == 400
    assert "Base URL" in r.json()["detail"] or "configurad" in r.json()["detail"].lower()

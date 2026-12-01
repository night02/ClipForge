"""Priority 1: honest social auth, encrypted secrets, real job cancellation."""
from __future__ import annotations

import json

import httpx

from app.core import cancellation
from app.core.secure_store import decrypt, encrypt, is_encrypted
from app.db.session import SessionLocal
from app.models.job import Job
from app.models.project import Project
from app.models.setting import Setting
from app.schemas.settings import AIProviderConfig
from app.services import job_service, settings_service, social_service


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text or json.dumps(self._payload)

    def json(self):
        return self._payload


def test_secure_store_roundtrip_and_legacy():
    token = encrypt("sk-super-secreto-123")
    assert is_encrypted(token)
    assert decrypt(token) == "sk-super-secreto-123"
    # Values written before encryption was introduced remain readable.
    assert decrypt("sk-ant-legacy") == "sk-ant-legacy"
    assert encrypt("") == ""


def test_ai_key_is_encrypted_at_rest_and_preserved(client):
    db = SessionLocal()
    try:
        settings_service.save_ai_config(db, AIProviderConfig(
            provider="openai", base_url="https://api.openai.com/v1",
            model="gpt-4o-mini", api_key="sk-visibility-123",
        ))
        raw = db.get(Setting, "ai.provider").value_json
        assert "sk-visibility-123" not in raw
        assert "dpapi:v1:" in raw or "plain:v1:" in raw
        assert settings_service.get_ai_config(db).api_key == "sk-visibility-123"

        # Empty field in the UI means "keep existing key".
        settings_service.save_ai_config(db, AIProviderConfig(
            provider="openai", base_url="https://api.openai.com/v1",
            model="gpt-4o-mini", api_key="",
        ))
        assert settings_service.get_ai_config(db).api_key == "sk-visibility-123"
    finally:
        db.close()


def test_social_test_calls_real_api_and_updates_status(client, monkeypatch):
    monkeypatch.setattr(
        social_service.httpx, "get",
        lambda *a, **k: FakeResponse(200, {
            "items": [{"id": "UC123", "snippet": {"title": "Canal Real"}}]
        }),
    )
    created = client.post("/api/social/accounts", json={
        "platform": "youtube", "account_name": "Temporario",
        "access_token": "token-valido",
    }).json()
    assert created["status"] == "connected"
    assert created["account_name"] == "Canal Real"
    assert created["account_id"] == "UC123"
    assert client.get("/api/social/accounts").json()[0]["has_access_token"]

    monkeypatch.setattr(social_service.httpx, "get", lambda *a, **k: FakeResponse(401, {"error": "invalid_token"}))
    result = client.post(f"/api/social/accounts/{created['id']}/test").json()
    assert result["ok"] is False
    assert "inválido" in result["detail"].lower()
    assert client.get("/api/social/accounts").json()[0]["status"] == "error"


def test_oauth_config_and_pkce_url(client):
    saved = client.put("/api/social/oauth/youtube/config", json={
        "client_id": "cliente.apps.googleusercontent.com",
        "client_secret": "segredo",
        "redirect_uri": "http://127.0.0.1:8765/api/social/oauth/callback",
    }).json()
    assert saved["has_client_secret"] is True
    assert "segredo" not in json.dumps(saved)

    url = client.get("/api/social/oauth/youtube/url").json()["url"]
    assert "accounts.google.com" in url
    assert "code_challenge=S256" not in url  # method is separate
    assert "code_challenge_method=S256" in url
    assert "state=" in url

    raw = SessionLocal().get(Setting, "social.oauth.youtube").value_json
    assert "segredo" not in raw


def test_cancel_running_job_is_allowed(client):
    db = SessionLocal()
    try:
        project = Project(name="cancel", source_type="upload")
        db.add(project)
        db.commit()
        db.refresh(project)
        job = job_service.create_job(db, job_type="generate_clips", project_id=project.id)
        job_service.mark_running(db, job.id, stage="transcribing", message="Transcrevendo")
    finally:
        db.close()
    r = client.post(f"/api/jobs/{job.id}/cancel")
    assert r.status_code == 200
    assert r.json()["status"] == "canceled"
    assert cancellation.is_requested(job.id)
    cancellation.forget(job.id)

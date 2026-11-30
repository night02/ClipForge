from app.services.url_import_service import validate_url, detect_platform


def test_validate_url_youtube():
    valid, msg, platform = validate_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert valid is True
    assert platform == "youtube"
    assert "YouTube" in msg


def test_validate_url_twitch():
    valid, msg, platform = validate_url("https://www.twitch.tv/videos/12345")
    assert valid is True
    assert platform == "twitch"


def test_validate_url_kick():
    valid, msg, platform = validate_url("https://kick.com/somechannel")
    assert valid is True
    assert platform == "kick"


def test_validate_url_generic():
    valid, msg, platform = validate_url("https://example.com/video.mp4")
    assert valid is True
    assert platform == "generic"


def test_validate_url_invalid_scheme():
    valid, msg, platform = validate_url("ftp://example.com/video.mp4")
    assert valid is False
    assert platform is None


def test_validate_url_empty():
    valid, msg, platform = validate_url("")
    assert valid is False


def test_validate_url_no_domain():
    valid, msg, platform = validate_url("https://")
    assert valid is False


def test_detect_platform_youtube_shorts():
    assert detect_platform("https://www.youtube.com/shorts/abc123") == "youtube"


def test_detect_platform_youtube_be():
    assert detect_platform("https://youtu.be/abc123") == "youtube"


def test_validate_endpoint(client):
    r = client.post("/api/urls/validate", json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
    assert r.status_code == 200
    data = r.json()
    assert data["valid"] is True
    assert data["platform"] == "youtube"


def test_validate_endpoint_invalid(client):
    r = client.post("/api/urls/validate", json={"url": "not-a-url"})
    assert r.status_code == 200
    data = r.json()
    assert data["valid"] is False


def test_import_url_requires_project(client):
    r = client.post("/api/videos/import-url", json={"project_id": 99999, "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
    assert r.status_code == 404

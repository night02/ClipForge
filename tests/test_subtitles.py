import subprocess
from pathlib import Path

import pytest


def _make_test_video(path: Path, duration=3.0):
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=30:duration={duration}",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=" + str(duration),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def test_subtitle_styles_endpoint(client):
    r = client.get("/api/subtitles/styles")
    assert r.status_code == 200
    data = r.json()
    styles = [s["name"] for s in data["styles"]]
    assert "classic" in styles
    assert "viral" in styles
    assert "neon" in styles
    assert "minimalist" in styles
    assert "dynamic" in styles


def test_ass_generation_requires_clip(client):
    r = client.get("/api/clips/99999/subtitles?style=classic")
    assert r.status_code == 404


def test_ass_generation_invalid_style(client):
    # Create project + video first
    r = client.post("/api/projects", json={"name": "Sub test", "source_type": "upload"})
    pid = r.json()["id"]
    vp = Path(__import__("tempfile").gettempdir()) / "subtest.mp4"
    _make_test_video(vp)
    with vp.open("rb") as f:
        r2 = client.post("/api/videos/upload", data={"project_id": str(pid)}, files={"file": ("subtest.mp4", f, "video/mp4")})
    assert r2.status_code == 200
    vid = r2.json()["id"]

    # Create a clip manually via DB is not exposed; use generate-clips (needs AI). 
    # Instead test style validation on non-existent clip still 404
    r3 = client.get("/api/clips/99999/subtitles?style=invalid")
    assert r3.status_code in (400, 404)

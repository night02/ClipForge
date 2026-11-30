import subprocess
import tempfile
from pathlib import Path


def _make_test_video(path: Path, duration=3.0):
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc=size=640x480:rate=30:duration={duration}",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=" + str(duration),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def test_generate_thumbnail():
    from app.services.thumbnail_service import generate_thumbnail
    vp = Path(tempfile.gettempdir()) / "thumbtest.mp4"
    _make_test_video(vp)
    out = Path(tempfile.gettempdir()) / "thumbtest.jpg"
    result = generate_thumbnail(vp, out, time_sec=1.0, width=320, height=180)
    assert result.exists()
    assert result.stat().st_size > 0


def test_generate_thumbnail_for_video():
    from app.services.thumbnail_service import generate_thumbnail_for_video
    vp = Path(tempfile.gettempdir()) / "thumbtest2.mp4"
    _make_test_video(vp)
    path = generate_thumbnail_for_video(str(vp), 999, time_sec=1.0)
    assert path is not None
    assert Path(path).exists()


def test_upload_generates_thumbnail(client):
    r = client.post("/api/projects", json={"name": "Thumb test", "source_type": "upload"})
    pid = r.json()["id"]
    vp = Path(tempfile.gettempdir()) / "thumbupload.mp4"
    _make_test_video(vp)
    with vp.open("rb") as f:
        r2 = client.post("/api/videos/upload", data={"project_id": str(pid)}, files={"file": ("thumbupload.mp4", f, "video/mp4")})
    assert r2.status_code == 200
    data = r2.json()
    assert data.get("thumbnail_path") is not None
    assert Path(data["thumbnail_path"]).exists()


def test_thumbnail_served(client):
    r = client.post("/api/projects", json={"name": "Thumb serve test", "source_type": "upload"})
    pid = r.json()["id"]
    vp = Path(tempfile.gettempdir()) / "thumbsrv.mp4"
    _make_test_video(vp)
    with vp.open("rb") as f:
        r2 = client.post("/api/videos/upload", data={"project_id": str(pid)}, files={"file": ("thumbsrv.mp4", f, "video/mp4")})
    thumb = r2.json().get("thumbnail_path")
    if thumb:
        r3 = client.get(f"/api/media/file?path={thumb}")
        assert r3.status_code == 200
        assert len(r3.content) > 0

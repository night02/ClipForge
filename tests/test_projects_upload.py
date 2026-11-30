import subprocess
from pathlib import Path


def _make_test_video(path: Path, duration=2.0):
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=30:duration={duration}",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=" + str(duration),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def test_create_project_and_upload(client, tmp_path: Path):
    # create project
    r = client.post("/api/projects", json={
        "name": "Teste Upload",
        "source_type": "upload",
        "language": "pt",
        "target_aspect": "9:16",
    })
    assert r.status_code == 200
    project = r.json()
    assert project["id"] > 0

    video_path = tmp_path / "sample.mp4"
    _make_test_video(video_path)

    with video_path.open("rb") as f:
        r2 = client.post("/api/videos/upload", data={"project_id": str(project["id"])}, files={"file": ("sample.mp4", f, "video/mp4")})
    assert r2.status_code == 200, r2.text
    v = r2.json()
    assert v["status"] == "ready"
    assert v["duration_sec"] is not None and v["duration_sec"] > 1.0
    assert v["width"] == 320
    assert v["height"] == 240
    assert Path(v["stored_path"]).exists()


def test_upload_rejects_bad_extension(client):
    r = client.post("/api/projects", json={"name": "Bad ext", "source_type": "upload"})
    pid = r.json()["id"]
    r2 = client.post("/api/videos/upload", data={"project_id": str(pid)}, files={"file": ("evil.exe", b"MZ", "application/octet-stream")})
    assert r2.status_code == 400

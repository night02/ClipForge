import subprocess
import tempfile
from pathlib import Path

from app.services.diarization_service import diarize_segments, _heuristic_diarization


def test_heuristic_diarization_basic():
    segments = [
        {"start": 0.0, "end": 2.0, "text": "Hello"},
        {"start": 2.1, "end": 4.0, "text": "World"},
        {"start": 6.0, "end": 8.0, "text": "New speaker"},  # gap > 1.5s
    ]
    result = _heuristic_diarization(segments)
    assert len(result) == 3
    assert result[0]["speaker"] == "Falante 1"
    assert result[1]["speaker"] == "Falante 1"
    assert result[2]["speaker"] == "Falante 2"


def test_diarize_segments_no_audio():
    segments = [
        {"start": 0.0, "end": 2.0, "text": "Hello"},
        {"start": 2.1, "end": 4.0, "text": "World"},
    ]
    result = diarize_segments(segments, audio_path=None)
    assert len(result) == 2
    assert all("speaker" in r for r in result)


def test_diarize_empty():
    result = diarize_segments([], audio_path=None)
    assert result == []


def test_diarize_single_segment():
    result = diarize_segments([{"start": 0.0, "end": 2.0, "text": "Hello"}], audio_path=None)
    assert len(result) == 1
    assert result[0]["speaker"] == "Falante 1"


def test_diarize_endpoint_not_found(client):
    r = client.post("/api/videos/99999/diarize")
    assert r.status_code == 404


def test_diarize_endpoint_no_transcript(client):
    # Create project + video
    r = client.post("/api/projects", json={"name": "Diar test", "source_type": "upload"})
    pid = r.json()["id"]
    import tempfile
    vp = Path(tempfile.gettempdir()) / "diartest.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30:duration=3",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(vp),
    ], check=True)
    with vp.open("rb") as f:
        r2 = client.post("/api/videos/upload", data={"project_id": str(pid)}, files={"file": ("diartest.mp4", f, "video/mp4")})
    vid = r2.json()["id"]
    # No transcript yet
    r3 = client.post(f"/api/videos/{vid}/diarize")
    assert r3.status_code == 404

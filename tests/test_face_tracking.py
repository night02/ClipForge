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


def test_face_analysis_no_faces_fallback():
    from app.services.face_tracking_service import analyze_video_faces
    vp = Path(tempfile.gettempdir()) / "ft_test.mp4"
    _make_test_video(vp)
    result = analyze_video_faces(str(vp), start_sec=0, end_sec=3)
    assert result["faces_found"] is False
    assert result["sample_count"] > 0
    assert "recommended_crop_x" in result
    assert "tracking_points" in result
    assert len(result["tracking_points"]) == result["sample_count"]


def test_compute_smart_crop_fallback():
    from app.services.face_tracking_service import compute_smart_crop_filter
    analysis = {"faces_found": False, "video_width": 1920, "video_height": 1080}
    vf = compute_smart_crop_filter(analysis, 1080, 1920)
    assert "crop=1080:1920" in vf
    assert "scale=" in vf


def test_face_analysis_endpoint_requires_video(client):
    r = client.get("/api/videos/99999/face-analysis")
    assert r.status_code == 404


def test_compute_smart_crop_with_faces():
    from app.services.face_tracking_service import compute_smart_crop_filter
    analysis = {
        "faces_found": True,
        "recommended_crop_x": 0.2,
        "crop_width_ratio": 0.5625,
        "video_width": 1920,
        "video_height": 1080,
    }
    vf = compute_smart_crop_filter(analysis, 1080, 1920)
    assert "crop=" in vf
    assert "scale=1080:1920" in vf

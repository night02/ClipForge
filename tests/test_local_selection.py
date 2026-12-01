import subprocess
from pathlib import Path
from types import SimpleNamespace

from app.services.local_selection_service import (
    suggest_clips_by_audio,
    suggest_clips_by_transcript,
    suggest_clips_local,
)


def _seg(start, end, text):
    return SimpleNamespace(start_sec=start, end_sec=end, text=text)


def test_transcript_selection_prefers_hooks():
    segments = [
        _seg(0, 8, "hoje eu vou mostrar uma coisa incrível que ninguém te conta"),
        _seg(8.5, 16, "então a gente começa devagar e vai aumentando"),
        _seg(16.5, 24, "olha isso, simplesmente inacreditável, você não vai acreditar"),
        _seg(24.5, 32, "e foi aí que tudo deu errado de um jeito absurdo"),
        _seg(32.5, 40, "no final, o segredo é sempre testar antes de publicar"),
    ]
    clips = suggest_clips_by_transcript(
        segments, video_duration=45, max_clips=3, min_dur=10, max_dur=20
    )
    assert clips
    assert len(clips) <= 3
    for c in clips:
        assert 0 <= c["start_sec"] < c["end_sec"] <= 45
        assert c["score"] > 0
        assert c["transcript_text"]
    # The "incrível / ninguém" and "inacreditável" windows should rank above plain speech.
    best = clips[0]["transcript_text"].lower()
    assert "incrível" in best or "inacreditável" in best


def test_transcript_selection_empty_returns_nothing():
    assert suggest_clips_by_transcript([], video_duration=100) == []


def _make_audio_video(path: Path, duration: float = 40.0):
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=30:duration={duration}",
        "-f", "lavfi", "-i", f"sine=frequency=300:duration={duration}",
        "-filter_complex",
        r"[1:a]volume=0.05,volume=enable='between(t,15,25)':volume=20[a]",
        "-map", "0:v", "-map", "[a]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
        str(path),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def test_audio_selection_finds_loud_region(tmp_path):
    video = tmp_path / "audio_test.mp4"
    _make_audio_video(video, duration=40.0)
    clips = suggest_clips_by_audio(
        video, video_duration=40.0, max_clips=2, min_dur=8, max_dur=12
    )
    assert clips
    # The only loud region is 15-25s, so at least one clip must overlap it.
    assert any(c["start_sec"] < 25 and c["end_sec"] > 15 for c in clips)
    assert all(c["category"] == "local_audio" for c in clips)


def test_local_selection_falls_back_to_audio(tmp_path):
    video = tmp_path / "fallback.mp4"
    _make_audio_video(video, duration=30.0)
    transcript = SimpleNamespace(segments=[])
    clips = suggest_clips_local(
        transcript, video, video_duration=30.0, max_clips=2, min_dur=8, max_dur=10
    )
    assert clips

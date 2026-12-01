from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.services.storage_service import ensure_within


def generate_thumbnail(
    video_path: str | Path,
    output_path: str | Path,
    *,
    time_sec: float = 1.0,
    width: int = 320,
    height: int = 180,
) -> Path:
    """Extract a single frame as a JPEG thumbnail."""
    src = Path(video_path)
    dst = Path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(max(0.0, time_sec)),
        "-i", str(src),
        "-frames:v", "1",
        "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black",
        "-q:v", "3",
        str(dst),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if p.returncode != 0 or not dst.exists():
        raise RuntimeError(f"Falha ao gerar thumbnail: {p.stderr[-200:]}")
    return dst


def generate_thumbnail_for_video(
    video_path: str | Path,
    video_id: int,
    *,
    time_sec: float = 1.0,
) -> str | None:
    """Generate and save a thumbnail for a video. Returns the path or None on failure."""
    try:
        thumb_dir = settings.resolved_storage_dir / "thumbnails"
        thumb_dir.mkdir(parents=True, exist_ok=True)
        out = thumb_dir / f"video_{video_id}.jpg"
        ensure_within(settings.resolved_storage_dir, out)
        generate_thumbnail(video_path, out, time_sec=time_sec)
        return str(out)
    except Exception:
        return None


def generate_thumbnail_for_clip(
    video_path: str | Path,
    clip_id: int,
    clip_start: float,
    clip_end: float,
    *,
    width: int = 320,
    height: int = 180,
) -> str | None:
    """Generate a thumbnail from the middle of a clip."""
    try:
        mid = clip_start + (clip_end - clip_start) / 2
        thumb_dir = settings.resolved_storage_dir / "thumbnails"
        thumb_dir.mkdir(parents=True, exist_ok=True)
        out = thumb_dir / f"clip_{clip_id}.jpg"
        ensure_within(settings.resolved_storage_dir, out)
        generate_thumbnail(video_path, out, time_sec=mid, width=width, height=height)
        return str(out)
    except Exception:
        return None

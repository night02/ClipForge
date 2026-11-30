from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.clip import Clip
from app.models.transcript import Transcript
from app.models.video import VideoAsset
from app.services.storage_service import ensure_within


class ClipRenderError(RuntimeError):
    pass


def _run(cmd: list[str], timeout: int = 600) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise ClipRenderError((p.stderr or p.stdout or "ffmpeg failed")[-2000:])


def render_clip(db: Session, clip: Clip, *, aspect: str = "9:16", resolution: str = "1080p", subtitle_style: str = "classic") -> Clip:
    video = db.get(VideoAsset, clip.video_id) if clip.video_id else None
    if not video:
        raise ClipRenderError("Vídeo do corte não encontrado.")
    src = Path(video.stored_path)
    if not src.exists():
        raise ClipRenderError("Arquivo de vídeo original não encontrado.")

    out_dir = settings.resolved_storage_dir / "clips"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"clip_{clip.id}_{aspect.replace(':','x')}.mp4"
    ensure_within(settings.resolved_storage_dir, out_path)

    # Dimensions
    target_w, target_h = {
        "9:16": (1080, 1920),
        "16:9": (1920, 1080),
        "1:1": (1080, 1080),
        "4:5": (1080, 1350),
    }.get(aspect, (1080, 1920))
    if resolution == "720p":
        scale = 720 / min(target_w, target_h) if min(target_w, target_h) > 0 else 1
        target_w, target_h = int(target_w * scale) // 2 * 2, int(target_h * scale) // 2 * 2

    # Build video filter: scale+crop to aspect (center crop fallback; smart tracking later)
    vf = (
        f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
        f"crop={target_w}:{target_h},setsar=1"
    )

    # Optional burned-in simple subtitles using drawtext for first MVP (ASS pipeline next)
    # We'll render without embedded subtitles in this base step; subtitle system comes next.
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(max(0, clip.start_sec)),
        "-to", str(clip.end_sec),
        "-i", str(src),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        str(out_path),
    ]
    _run(cmd, timeout=900)

    clip.output_path = str(out_path)
    clip.status = "ready"
    clip.aspect = aspect
    clip.subtitle_style = subtitle_style
    db.commit()
    db.refresh(clip)
    return clip


def create_clips_from_suggestions(db: Session, *, project_id: int, video_id: int, suggestions: list[dict[str, Any]], aspect: str) -> list[Clip]:
    clips: list[Clip] = []
    for s in suggestions:
        clip = Clip(
            project_id=project_id,
            video_id=video_id,
            title=s.get("title") or "Corte sugerido",
            description=s.get("description"),
            category=s.get("category"),
            rationale=s.get("rationale"),
            score=s.get("score"),
            start_sec=float(s["start_sec"]),
            end_sec=float(s["end_sec"]),
            transcript_text=s.get("transcript_text"),
            status="suggested",
            aspect=aspect,
        )
        db.add(clip)
        clips.append(clip)
    db.commit()
    for c in clips:
        db.refresh(c)
    return clips

from __future__ import annotations

import json
import subprocess
import threading
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.cancellation import JobCanceled, get as get_cancel_event
from app.core.config import settings
from app.models.clip import Clip
from app.models.transcript import Transcript
from app.models.video import VideoAsset
from app.services.storage_service import ensure_within
from app.services.subtitle_service import generate_ass_for_clip, STYLES
from app.services.face_tracking_service import analyze_video_faces, compute_smart_crop_filter
from app.services.thumbnail_service import generate_thumbnail_for_clip


class ClipRenderError(RuntimeError):
    pass


def _run(cmd: list[str], timeout: int = 600, cwd: str | None = None, job_id: int | None = None) -> None:
    event = get_cancel_event(job_id) if job_id is not None else None
    p = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=cwd
    )
    stop = threading.Event()

    def _watch_cancel() -> None:
        while not stop.wait(0.25):
            if event is not None and event.is_set():
                p.terminate()
                return

    watcher = None
    if event is not None:
        watcher = threading.Thread(target=_watch_cancel, name="clipforge-ffmpeg-cancel", daemon=True)
        watcher.start()
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
        raise ClipRenderError("Timeout ao renderizar o vídeo.") from None
    finally:
        stop.set()
        if watcher is not None:
            watcher.join(timeout=1)
    if event is not None and event.is_set():
        raise JobCanceled("Renderização cancelada pelo usuário.")
    if p.returncode != 0:
        raise ClipRenderError((err or out or "ffmpeg failed")[-2000:])


def render_clip(db: Session, clip: Clip, *, aspect: str = "9:16", resolution: str = "1080p", subtitle_style: str = "classic", enable_face_tracking: bool = False, job_id: int | None = None) -> Clip:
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

    # Build video filter: smart crop based on face tracking or center crop fallback
    if enable_face_tracking and aspect in ("9:16", "4:5", "1:1"):
        try:
            analysis = analyze_video_faces(str(src), start_sec=clip.start_sec, end_sec=clip.end_sec)
            vf = compute_smart_crop_filter(analysis, target_w, target_h)
        except Exception as e:
            import logging
            logging.getLogger("clipforge").warning("Face tracking failed, using center crop: %s", e)
            vf = (
                f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
                f"crop={target_w}:{target_h},setsar=1"
            )
    else:
        vf = (
            f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
            f"crop={target_w}:{target_h},setsar=1"
        )

    # Generate ASS subtitle file and burn in if transcript exists and style is valid
    ass_path = None
    ffmpeg_cwd = None
    if subtitle_style and subtitle_style in STYLES:
        try:
            ass_path = generate_ass_for_clip(
                db, clip, style_name=subtitle_style, width=target_w, height=target_h,
                output_dir=settings.resolved_storage_dir / "temp",
            )
            # Run FFmpeg from the ASS folder and reference only the file name.
            # This avoids all escaping problems with spaces / drive letters on Windows.
            ffmpeg_cwd = str(ass_path.parent)
            vf = vf + f",subtitles={ass_path.name}"
        except Exception as e:
            # Don't fail render if subtitles fail; log and continue
            import logging
            logging.getLogger("clipforge").warning("Subtitle generation failed: %s", e)
            ass_path = None
            ffmpeg_cwd = None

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
    _run(cmd, timeout=900, cwd=ffmpeg_cwd, job_id=job_id)

    # Clean up temp ASS file
    if ass_path is not None:
        try:
            ass_path.unlink(missing_ok=True)
        except Exception:
            pass

    # Generate thumbnail
    try:
        thumb = generate_thumbnail_for_clip(str(src), clip.id, clip.start_sec, clip.end_sec)
        if thumb:
            clip.thumbnail_path = thumb
    except Exception:
        pass

    clip.output_path = str(out_path)
    clip.status = "ready"
    clip.aspect = aspect
    clip.subtitle_style = subtitle_style
    db.commit()
    db.refresh(clip)
    return clip


def create_clips_from_suggestions(db: Session, *, project_id: int, video_id: int, suggestions: list[dict[str, Any]], aspect: str) -> list[Clip]:
    video = db.get(VideoAsset, video_id) if video_id else None
    src_path = video.stored_path if video else None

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
        # Generate thumbnail for each clip
        if src_path:
            try:
                thumb = generate_thumbnail_for_clip(src_path, c.id, c.start_sec, c.end_sec)
                if thumb:
                    c.thumbnail_path = thumb
                    db.commit()
            except Exception:
                pass
    return clips

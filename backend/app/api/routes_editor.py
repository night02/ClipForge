from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import settings
from app.models.clip import Clip
from app.models.video import VideoAsset
from app.services.storage_service import ensure_within

router = APIRouter()


def _get_video_path(video_id: int, db: Session) -> Path:
    video = db.get(VideoAsset, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado")
    p = Path(video.stored_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Arquivo de vídeo não encontrado")
    try:
        ensure_within(settings.resolved_storage_dir, p)
    except ValueError:
        raise HTTPException(status_code=403, detail="Acesso negado")
    return p


@router.get("/editor/video/{video_id}")
def stream_video(video_id: int, request: Request, db: Session = Depends(get_db)):
    """Stream video with HTTP range support for the player."""
    path = _get_video_path(video_id, db)
    file_size = path.stat().st_size
    content_type = "video/mp4"

    # Handle range requests
    range_header = request.headers.get("range")
    if range_header:
        # Parse range
        range_match = range_header.replace("bytes=", "").split("-")
        start = int(range_match[0]) if range_match[0] else 0
        end = int(range_match[1]) if len(range_match) > 1 and range_match[1] else file_size - 1
        end = min(end, file_size - 1)
        chunk_size = end - start + 1

        def iter_file():
            with path.open("rb") as f:
                f.seek(start)
                remaining = chunk_size
                while remaining > 0:
                    read_size = min(remaining, 1024 * 1024)
                    data = f.read(read_size)
                    if not data:
                        break
                    remaining -= len(data)
                    yield data

        return Response(
            content=iter_file(),
            status_code=206,
            media_type=content_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_size),
            },
        )

    return FileResponse(str(path), media_type=content_type, headers={"Accept-Ranges": "bytes"})


@router.get("/editor/video/{video_id}/info")
def video_info(video_id: int, db: Session = Depends(get_db)):
    """Get video metadata for the editor."""
    video = db.get(VideoAsset, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado")
    return {
        "id": video.id,
        "duration_sec": video.duration_sec,
        "width": video.width,
        "height": video.height,
        "fps": video.fps,
        "aspect_ratio": f"{video.width}:{video.height}" if video.width and video.height else None,
    }


@router.post("/editor/clips/{clip_id}/split")
def split_clip(clip_id: int, payload: dict, db: Session = Depends(get_db)):
    """Split a clip at a given timestamp, creating two new clips."""
    clip = db.get(Clip, clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Corte não encontrado")

    split_at = payload.get("split_at_sec")
    if split_at is None:
        raise HTTPException(status_code=400, detail="split_at_sec é obrigatório")
    split_at = float(split_at)

    if not (clip.start_sec < split_at < clip.end_sec):
        raise HTTPException(status_code=400, detail="Ponto de divisão deve estar dentro do corte")

    # Create two new clips
    clip1 = Clip(
        project_id=clip.project_id,
        video_id=clip.video_id,
        title=f"{clip.title} (parte 1)",
        description=clip.description,
        category=clip.category,
        rationale=clip.rationale,
        score=clip.score,
        start_sec=clip.start_sec,
        end_sec=split_at,
        transcript_text=clip.transcript_text,
        status="suggested",
        aspect=clip.aspect,
        subtitle_style=clip.subtitle_style,
    )
    clip2 = Clip(
        project_id=clip.project_id,
        video_id=clip.video_id,
        title=f"{clip.title} (parte 2)",
        description=clip.description,
        category=clip.category,
        rationale=clip.rationale,
        score=clip.score,
        start_sec=split_at,
        end_sec=clip.end_sec,
        transcript_text=clip.transcript_text,
        status="suggested",
        aspect=clip.aspect,
        subtitle_style=clip.subtitle_style,
    )
    db.add(clip1)
    db.add(clip2)

    # Mark original as split (keep it but update status)
    clip.status = "split"
    db.commit()
    db.refresh(clip1)
    db.refresh(clip2)

    return {
        "original_id": clip.id,
        "clip1": {"id": clip1.id, "start_sec": clip1.start_sec, "end_sec": clip1.end_sec, "title": clip1.title},
        "clip2": {"id": clip2.id, "start_sec": clip2.start_sec, "end_sec": clip2.end_sec, "title": clip2.title},
    }


@router.post("/editor/clips/{clip_id}/trim")
def trim_clip(clip_id: int, payload: dict, db: Session = Depends(get_db)):
    """Adjust clip start/end timestamps."""
    clip = db.get(Clip, clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Corte não encontrado")

    new_start = payload.get("start_sec")
    new_end = payload.get("end_sec")

    if new_start is not None:
        new_start = float(new_start)
        if new_start < 0:
            raise HTTPException(status_code=400, detail="start_sec não pode ser negativo")
        if new_end is not None and new_start >= float(new_end):
            raise HTTPException(status_code=400, detail="start_sec deve ser menor que end_sec")
        clip.start_sec = new_start

    if new_end is not None:
        new_end = float(new_end)
        video = db.get(VideoAsset, clip.video_id) if clip.video_id else None
        max_dur = video.duration_sec if video and video.duration_sec else float("inf")
        if new_end > max_dur:
            raise HTTPException(status_code=400, detail=f"end_sec não pode exceder a duração do vídeo ({max_dur:.1f}s)")
        if new_start is not None and new_end <= float(new_start):
            raise HTTPException(status_code=400, detail="end_sec deve ser maior que start_sec")
        if new_start is None and new_end <= clip.start_sec:
            raise HTTPException(status_code=400, detail="end_sec deve ser maior que start_sec")
        clip.end_sec = new_end

    db.commit()
    db.refresh(clip)
    return {
        "id": clip.id,
        "start_sec": clip.start_sec,
        "end_sec": clip.end_sec,
        "duration": round(clip.end_sec - clip.start_sec, 3),
    }


@router.get("/editor/clips/{clip_id}/frame")
def get_frame(clip_id: int, time_sec: float = 0.0, db: Session = Depends(get_db)):
    """Extract a single frame from the clip's video at a given timestamp."""
    import subprocess
    import tempfile

    clip = db.get(Clip, clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Corte não encontrado")
    video = db.get(VideoAsset, clip.video_id) if clip.video_id else None
    if not video:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado")

    path = Path(video.stored_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Arquivo não encontrado")

    # Clamp time to clip range
    actual_time = clip.start_sec + time_sec
    actual_time = max(clip.start_sec, min(clip.end_sec, actual_time))

    tmp = Path(tempfile.gettempdir()) / f"frame_{clip_id}_{int(time_sec * 1000)}.jpg"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(actual_time),
        "-i", str(path),
        "-frames:v", "1",
        "-q:v", "3",
        str(tmp),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if p.returncode != 0 or not tmp.exists():
        raise HTTPException(status_code=500, detail=f"Falha ao extrair frame: {p.stderr[-200:]}")

    return FileResponse(str(tmp), media_type="image/jpeg")

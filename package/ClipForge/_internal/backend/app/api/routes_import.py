from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import settings
from app.models.project import Project
from app.models.video import VideoAsset
from app.services.ffmpeg_service import FFmpegError, extract_media_info
from app.services.url_import_service import (
    URLImportError,
    detect_platform,
    download_video,
    get_video_info,
    validate_url,
)

router = APIRouter()


class URLImportRequest(BaseModel):
    project_id: int
    url: str = Field(min_length=1)
    max_height: int = Field(default=1080, ge=360, le=2160)


class URLValidateRequest(BaseModel):
    url: str = Field(min_length=1)


@router.post("/urls/validate")
def validate_import_url(payload: URLValidateRequest):
    is_valid, message, platform = validate_url(payload.url)
    info = None
    if is_valid:
        try:
            info = get_video_info(payload.url)
        except URLImportError as e:
            info = {"error": str(e)}
    return {
        "valid": is_valid,
        "message": message,
        "platform": platform,
        "platform_name": {
            "youtube": "YouTube",
            "twitch": "Twitch",
            "kick": "Kick",
            "generic": "URL direta",
        }.get(platform, platform),
        "info": info,
    }


@router.post("/videos/import-url")
def import_from_url(payload: URLImportRequest, db: Session = Depends(get_db)):
    project = db.get(Project, payload.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Projeto não encontrado")

    is_valid, message, platform = validate_url(payload.url)
    if not is_valid:
        raise HTTPException(status_code=400, detail=message)

    # Get video info first
    try:
        info = get_video_info(payload.url)
    except URLImportError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Check for live streams
    if info.get("is_live"):
        raise HTTPException(
            status_code=400,
            detail="Transmissões ao vivo não são suportadas para importação. Use o módulo de Lives.",
        )

    # Download video
    dest_dir = settings.resolved_storage_dir / "originals"
    try:
        downloaded_path = download_video(payload.url, dest_dir, max_height=payload.max_height)
    except URLImportError as e:
        raise HTTPException(status_code=500, detail=str(e))

    # Probe the downloaded file
    try:
        media_info = extract_media_info(downloaded_path)
    except Exception as e:
        # Clean up downloaded file on failure
        try:
            downloaded_path.unlink(missing_ok=True)
        except Exception:
            pass
        raise HTTPException(status_code=400, detail=f"ffprobe falhou: {e}")

    # Create video asset
    video = VideoAsset(
        project_id=project.id,
        original_filename=downloaded_path.name,
        stored_path=str(downloaded_path),
        mime_type="video/mp4",
        size_bytes=media_info.get("size_bytes") or downloaded_path.stat().st_size,
        duration_sec=media_info.get("duration_sec"),
        width=media_info.get("width"),
        height=media_info.get("height"),
        fps=media_info.get("fps"),
        status="ready",
    )
    db.add(video)
    if project.status == "created":
        project.status = "imported"
    db.commit()
    db.refresh(video)

    return {
        "id": video.id,
        "project_id": video.project_id,
        "original_filename": video.original_filename,
        "stored_path": video.stored_path,
        "size_bytes": video.size_bytes,
        "duration_sec": video.duration_sec,
        "width": video.width,
        "height": video.height,
        "fps": video.fps,
        "status": video.status,
        "source_url": payload.url,
        "platform": platform,
        "title": info.get("title"),
    }

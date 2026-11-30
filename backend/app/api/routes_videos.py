from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import settings
from app.models.project import Project
from app.models.video import VideoAsset
from app.services.ffmpeg_service import FFmpegError, extract_media_info
from app.services.storage_service import unique_path
from app.services.thumbnail_service import generate_thumbnail_for_video

router = APIRouter()

ALLOWED_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}


@router.get("/videos")
def list_videos(project_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(VideoAsset).order_by(VideoAsset.created_at.desc())
    if project_id is not None:
        stmt = stmt.where(VideoAsset.project_id == project_id)
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": v.id,
            "project_id": v.project_id,
            "original_filename": v.original_filename,
            "stored_path": v.stored_path,
            "thumbnail_path": v.thumbnail_path,
            "size_bytes": v.size_bytes,
            "duration_sec": v.duration_sec,
            "width": v.width,
            "height": v.height,
            "fps": v.fps,
            "status": v.status,
            "created_at": v.created_at,
        }
        for v in rows
    ]


@router.post("/videos/upload")
async def upload_video(
    project_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    filename = file.filename or "upload.mp4"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    dest_dir = settings.resolved_storage_dir / "originals"
    dest = unique_path(dest_dir, filename)

    size = 0
    try:
        with dest.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                out.write(chunk)
    finally:
        await file.close()

    try:
        info = extract_media_info(dest)
    except FFmpegError as e:
        video = VideoAsset(
            project_id=project.id,
            original_filename=filename,
            stored_path=str(dest),
            mime_type=file.content_type,
            size_bytes=size,
            status="error",
        )
        db.add(video)
        project.status = "error"
        db.commit()
        db.refresh(video)
        raise HTTPException(status_code=400, detail=f"ffprobe failed: {e}") from e

    video = VideoAsset(
        project_id=project.id,
        original_filename=filename,
        stored_path=str(dest),
        mime_type=file.content_type,
        size_bytes=size or info.get("size_bytes"),
        duration_sec=info.get("duration_sec"),
        width=info.get("width"),
        height=info.get("height"),
        fps=info.get("fps"),
        status="ready",
    )
    db.add(video)
    if project.status == "created":
        project.status = "imported"
    db.commit()
    db.refresh(video)

    # Generate thumbnail
    thumb = generate_thumbnail_for_video(str(dest), video.id, time_sec=min(1.0, (info.get("duration_sec") or 2) / 2))
    if thumb:
        video.thumbnail_path = thumb
        db.commit()
        db.refresh(video)

    return {
        "id": video.id,
        "project_id": video.project_id,
        "original_filename": video.original_filename,
        "stored_path": video.stored_path,
        "thumbnail_path": video.thumbnail_path,
        "size_bytes": video.size_bytes,
        "duration_sec": video.duration_sec,
        "width": video.width,
        "height": video.height,
        "fps": video.fps,
        "status": video.status,
    }

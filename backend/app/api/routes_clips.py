from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.clip import Clip
from app.schemas.clip import ClipOut, ClipUpdate
from app.services.clip_service import ClipRenderError, render_clip

router = APIRouter()


@router.get("/clips", response_model=list[ClipOut])
def list_clips(project_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(Clip).order_by(Clip.created_at.desc())
    if project_id is not None:
        stmt = stmt.where(Clip.project_id == project_id)
    return db.execute(stmt).scalars().all()


@router.get("/clips/{clip_id}", response_model=ClipOut)
def get_clip(clip_id: int, db: Session = Depends(get_db)):
    clip = db.get(Clip, clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    return clip


@router.patch("/clips/{clip_id}", response_model=ClipOut)
def patch_clip(clip_id: int, payload: ClipUpdate, db: Session = Depends(get_db)):
    clip = db.get(Clip, clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    data = payload.model_dump(exclude_unset=True)
    if "start_sec" in data or "end_sec" in data:
        start = data.get("start_sec", clip.start_sec)
        end = data.get("end_sec", clip.end_sec)
        if end <= start:
            raise HTTPException(status_code=400, detail="end_sec must be greater than start_sec")
    for k, v in data.items():
        setattr(clip, k, v)
    db.commit()
    db.refresh(clip)
    return clip


@router.post("/clips/{clip_id}/render", response_model=ClipOut)
def render_clip_endpoint(clip_id: int, payload: dict | None = None, db: Session = Depends(get_db)):
    clip = db.get(Clip, clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    payload = payload or {}
    aspect = payload.get("aspect") or clip.aspect or "9:16"
    resolution = payload.get("resolution") or "1080p"
    subtitle_style = payload.get("subtitle_style") or clip.subtitle_style or "classic"
    enable_face_tracking = bool(payload.get("enable_face_tracking", False))
    try:
        clip = render_clip(db, clip, aspect=aspect, resolution=resolution, subtitle_style=subtitle_style, enable_face_tracking=enable_face_tracking)
    except ClipRenderError as e:
        clip.status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))
    return clip

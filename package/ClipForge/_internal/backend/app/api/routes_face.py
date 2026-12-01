from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.clip import Clip
from app.models.video import VideoAsset
from app.services.face_tracking_service import FaceTrackingError, analyze_video_faces

router = APIRouter()


@router.get("/clips/{clip_id}/face-analysis")
def analyze_clip_faces(clip_id: int, db: Session = Depends(get_db)):
    clip = db.get(Clip, clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    video = db.get(VideoAsset, clip.video_id) if clip.video_id else None
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    try:
        analysis = analyze_video_faces(video.stored_path, start_sec=clip.start_sec, end_sec=clip.end_sec)
    except FaceTrackingError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return analysis


@router.get("/videos/{video_id}/face-analysis")
def analyze_video_faces_endpoint(
    video_id: int,
    start: float = 0.0,
    end: float | None = None,
    db: Session = Depends(get_db),
):
    video = db.get(VideoAsset, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    try:
        analysis = analyze_video_faces(video.stored_path, start_sec=start, end_sec=end)
    except FaceTrackingError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return analysis

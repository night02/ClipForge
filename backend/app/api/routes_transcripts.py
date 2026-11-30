from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.transcript import Transcript, TranscriptSegment
from app.models.video import VideoAsset

router = APIRouter()


@router.get("/videos/{video_id}/transcript")
def get_transcript(video_id: int, db: Session = Depends(get_db)):
    video = db.get(VideoAsset, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    t = db.query(Transcript).filter(Transcript.video_id == video_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transcript not found")
    segs = db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == t.id).order_by(TranscriptSegment.start_sec).all()
    return {
        "id": t.id,
        "video_id": t.video_id,
        "language": t.language,
        "model": t.model,
        "text": t.text,
        "segments": [
            {"id": s.id, "start_sec": s.start_sec, "end_sec": s.end_sec, "text": s.text, "speaker": s.speaker}
            for s in segs
        ],
    }

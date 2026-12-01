from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.transcript import Transcript, TranscriptSegment
from app.models.video import VideoAsset
from app.services.transcription_service import apply_diarization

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


@router.post("/videos/{video_id}/diarize")
def diarize_video_transcript(video_id: int, db: Session = Depends(get_db)):
    video = db.get(VideoAsset, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado")
    t = db.query(Transcript).filter(Transcript.video_id == video_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transcrição não encontrada. Transcreva primeiro.")
    try:
        apply_diarization(db, t)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Falha na diarização: {e}")
    segs = db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == t.id).order_by(TranscriptSegment.start_sec).all()
    return {
        "id": t.id,
        "video_id": t.video_id,
        "segments": [
            {"id": s.id, "start_sec": s.start_sec, "end_sec": s.end_sec, "text": s.text, "speaker": s.speaker}
            for s in segs
        ],
    }

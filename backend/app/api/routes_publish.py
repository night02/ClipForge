from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.publish_job import PublishJob
from app.services import publish_service

router = APIRouter()


class QueueIn(BaseModel):
    clip_id: int
    account_id: int
    scheduled_at: str | None = None


def _to_out(j: PublishJob) -> dict[str, Any]:
    return {
        "id": j.id,
        "clip_id": j.clip_id,
        "account_id": j.account_id,
        "platform": j.platform,
        "status": j.status,
        "scheduled_at": j.scheduled_at.isoformat() if j.scheduled_at else None,
        "published_url": j.published_url,
        "error": j.error,
        "created_at": j.created_at.isoformat() if j.created_at else None,
    }


@router.post("/publish/queue")
def queue_publish(payload: QueueIn, db: Session = Depends(get_db)):
    try:
        sched = datetime.fromisoformat(payload.scheduled_at) if payload.scheduled_at else None
    except ValueError:
        raise HTTPException(status_code=400, detail="scheduled_at inválido")
    try:
        job = publish_service.queue_publish(db, payload.clip_id, payload.account_id, sched)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _to_out(job)


@router.get("/publish/queue")
def list_queue(db: Session = Depends(get_db)):
    jobs = publish_service.list_publish_jobs(db)
    return [_to_out(j) for j in jobs]


@router.post("/publish/queue/{job_id}/run")
def run_publish(job_id: int, db: Session = Depends(get_db)):
    try:
        job = publish_service.process_publish(db, job_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _to_out(job)


@router.post("/publish/queue/{job_id}/retry")
def retry_publish(job_id: int, db: Session = Depends(get_db)):
    try:
        job = publish_service.retry_publish_job(db, job_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _to_out(job)


@router.post("/publish/queue/{job_id}/cancel")
def cancel_publish(job_id: int, db: Session = Depends(get_db)):
    try:
        job = publish_service.cancel_publish_job(db, job_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _to_out(job)


@router.delete("/publish/queue/{job_id}")
def delete_publish(job_id: int, db: Session = Depends(get_db)):
    job = db.get(PublishJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job não encontrado")
    db.delete(job)
    db.commit()
    return {"deleted": True}

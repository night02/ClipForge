from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.batch import Batch
from app.models.job import Job
from app.services import batch_service
from app.tasks.batch_runner import cancel_job_cooperative, submit_batch

router = APIRouter()


class BatchCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    items: list[dict] = Field(min_length=1)
    max_concurrent: int = Field(default=1, ge=1, le=4)


class BatchOut(BaseModel):
    id: int
    name: str
    status: str
    total_items: int
    completed_items: int
    failed_items: int
    canceled_items: int
    progress: float
    max_concurrent: int
    error: str | None
    created_at: str
    started_at: str | None
    finished_at: str | None

    class Config:
        from_attributes = True


def _batch_to_dict(b: Batch) -> dict:
    return {
        "id": b.id,
        "name": b.name,
        "status": b.status,
        "total_items": b.total_items,
        "completed_items": b.completed_items,
        "failed_items": b.failed_items,
        "canceled_items": b.canceled_items,
        "progress": b.progress,
        "max_concurrent": b.max_concurrent,
        "error": b.error,
        "created_at": b.created_at.isoformat() if b.created_at else None,
        "started_at": b.started_at.isoformat() if b.started_at else None,
        "finished_at": b.finished_at.isoformat() if b.finished_at else None,
    }


@router.post("/batches")
def create_batch(payload: BatchCreateRequest, db: Session = Depends(get_db)):
    batch = batch_service.create_batch(
        db, name=payload.name, items=payload.items, max_concurrent=payload.max_concurrent
    )
    submit_batch(batch.id)
    return _batch_to_dict(batch)


@router.get("/batches")
def list_batches(limit: int = 50, db: Session = Depends(get_db)):
    batches = batch_service.list_batches(db, limit=limit)
    return [_batch_to_dict(b) for b in batches]


@router.get("/batches/{batch_id}")
def get_batch(batch_id: int, db: Session = Depends(get_db)):
    batch = db.get(Batch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Lote não encontrado")
    jobs = batch_service.get_batch_jobs(db, batch_id)
    return {
        **_batch_to_dict(batch),
        "jobs": [
            {
                "id": j.id,
                "type": j.type,
                "status": j.status,
                "progress": j.progress,
                "stage": j.stage,
                "message": j.message,
                "error": j.error,
                "project_id": j.project_id,
                "video_id": j.video_id,
            }
            for j in jobs
        ],
    }


@router.post("/batches/{batch_id}/pause")
def pause_batch(batch_id: int, db: Session = Depends(get_db)):
    batch = batch_service.pause_batch(db, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Lote não encontrado")
    return _batch_to_dict(batch)


@router.post("/batches/{batch_id}/resume")
def resume_batch(batch_id: int, db: Session = Depends(get_db)):
    batch = batch_service.resume_batch(db, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Lote não encontrado")
    # Re-submit if needed
    if batch.status == "running":
        submit_batch(batch.id)
    return _batch_to_dict(batch)


@router.post("/batches/{batch_id}/cancel")
def cancel_batch(batch_id: int, db: Session = Depends(get_db)):
    batch = batch_service.cancel_batch(db, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Lote não encontrado")
    return _batch_to_dict(batch)


@router.post("/jobs/{job_id}/cancel-cooperative")
def cancel_job_cooperative_endpoint(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job não encontrado")
    terminated = cancel_job_cooperative(job_id)
    job.status = "canceled"
    job.message = f"Cancelado ({terminated} subprocessos interrompidos)"
    job.finished_at = batch_service.utcnow()
    db.commit()
    return {"canceled": True, "subprocesses_terminated": terminated}


@router.get("/system/resources")
def get_system_resources():
    return {
        "resources": batch_service.get_system_resources(),
        "storage": batch_service.get_storage_usage(),
    }

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.job import Job


def utcnow():
    return datetime.now(timezone.utc)


def create_job(db: Session, *, job_type: str, project_id: int | None = None, video_id: int | None = None, payload: dict[str, Any] | None = None) -> Job:
    job = Job(
        project_id=project_id,
        video_id=video_id,
        type=job_type,
        status="queued",
        progress=0.0,
        stage="queued",
        message="Aguardando na fila",
        payload_json=json.dumps(payload or {}, ensure_ascii=False),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def update_job(db: Session, job_id: int, **fields: Any) -> Job | None:
    job = db.get(Job, job_id)
    if not job:
        return None
    for k, v in fields.items():
        if k == "result" :
            setattr(job, "result_json", json.dumps(v, ensure_ascii=False))
        elif hasattr(job, k):
            setattr(job, k, v)
    db.commit()
    db.refresh(job)
    return job


def mark_running(db: Session, job_id: int, stage: str = "running", message: str | None = None) -> Job | None:
    return update_job(db, job_id, status="running", stage=stage, message=message, started_at=utcnow(), progress=max(0.01, 0.0))


def mark_completed(db: Session, job_id: int, message: str = "Concluído", result: dict[str, Any] | None = None) -> Job | None:
    return update_job(db, job_id, status="completed", stage="completed", message=message, progress=1.0, finished_at=utcnow(), result=result or {})


def mark_failed(db: Session, job_id: int, error: str, stage: str = "failed") -> Job | None:
    return update_job(db, job_id, status="failed", stage=stage, message="Falha", error=error[:4000], finished_at=utcnow())


def mark_canceled(db: Session, job_id: int, message: str = "Cancelado") -> Job | None:
    return update_job(db, job_id, status="canceled", stage="canceled", message=message, finished_at=utcnow())


def get_job(db: Session, job_id: int) -> Job | None:
    return db.get(Job, job_id)


def list_jobs(db: Session, limit: int = 50) -> list[Job]:
    limit = max(1, min(limit, 200))
    return db.execute(select(Job).order_by(Job.created_at.desc()).limit(limit)).scalars().all()

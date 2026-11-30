from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.job import Job
from app.models.project import Project
from app.models.video import VideoAsset
from app.schemas.job import JobOut
from app.services import job_service
from app.tasks.runner import submit_generate_clips
from app.core.config import settings

router = APIRouter()


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(limit: int = 50, db: Session = Depends(get_db)):
    return job_service.list_jobs(db, limit=limit)


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/jobs/generate-clips", response_model=JobOut)
def create_generate_clips_job(payload: dict, db: Session = Depends(get_db)):
    project_id = int(payload.get("project_id"))
    video_id = payload.get("video_id")
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if video_id is not None:
        video = db.get(VideoAsset, int(video_id))
        if not video or video.project_id != project.id:
            raise HTTPException(status_code=404, detail="Video not found for project")
    else:
        video = db.query(VideoAsset).filter(VideoAsset.project_id == project.id).order_by(VideoAsset.created_at.desc()).first()
        if not video:
            raise HTTPException(status_code=400, detail="Project has no video")

    job = job_service.create_job(db, job_type="generate_clips", project_id=project.id, video_id=video.id, payload={
        "max_clips": int(payload.get("max_clips", 5)),
        "min_duration_sec": float(payload.get("min_duration_sec", 15)),
        "max_duration_sec": float(payload.get("max_duration_sec", 60)),
        "aspect": payload.get("aspect") or project.target_aspect or "9:16",
    })
    submit_generate_clips(job.id, max_workers=max(1, int(settings.max_concurrent_jobs)))
    return job


@router.post("/jobs/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status in {"completed", "failed", "canceled"}:
        return job
    # Cooperative cancellation is limited in MVP; mark canceled for queued jobs.
    if job.status == "queued":
        job = job_service.mark_canceled(db, job_id)
        return job
    raise HTTPException(status_code=409, detail="Cancelamento cooperativo para jobs em execução será expandido; tente novamente quando estiver em fila.")

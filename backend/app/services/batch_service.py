from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.batch import Batch
from app.models.job import Job
from app.services import job_service

# Subprocess tracking for cooperative cancellation
_active_subprocesses: dict[int, list] = {}  # job_id -> list of subprocess.Popen
_subprocess_lock = threading.Lock()


def register_subprocess(job_id: int, proc) -> None:
    with _subprocess_lock:
        _active_subprocesses.setdefault(job_id, []).append(proc)


def unregister_subprocess(job_id: int, proc) -> None:
    with _subprocess_lock:
        if job_id in _active_subprocesses:
            try:
                _active_subprocesses[job_id].remove(proc)
            except ValueError:
                pass
            if not _active_subprocesses[job_id]:
                del _active_subprocesses[job_id]


def cancel_subprocesses(job_id: int) -> int:
    """Terminate all tracked subprocesses for a job. Returns count terminated."""
    count = 0
    with _subprocess_lock:
        procs = list(_active_subprocesses.get(job_id, []))
    for proc in procs:
        try:
            proc.terminate()
            count += 1
        except Exception:
            try:
                proc.kill()
                count += 1
            except Exception:
                pass
    return count


def utcnow():
    return datetime.now(timezone.utc)


def create_batch(db: Session, *, name: str, items: list[dict[str, Any]], max_concurrent: int = 1) -> Batch:
    """Create a batch with multiple items. Each item is a dict with job params."""
    batch = Batch(
        name=name,
        status="queued",
        total_items=len(items),
        max_concurrent=max(1, min(max_concurrent, 4)),
        payload_json=json.dumps({"items": items}, ensure_ascii=False),
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)

    # Create individual jobs
    for item in items:
        job = Job(
            project_id=item.get("project_id"),
            video_id=item.get("video_id"),
            batch_id=batch.id,
            type=item.get("type", "generate_clips"),
            status="queued",
            progress=0.0,
            stage="queued",
            message="Aguardando na fila do lote",
            payload_json=json.dumps(item.get("payload", {}), ensure_ascii=False),
        )
        db.add(job)
    db.commit()

    return batch


def get_batch(db: Session, batch_id: int) -> Batch | None:
    return db.get(Batch, batch_id)


def list_batches(db: Session, limit: int = 50) -> list[Batch]:
    limit = max(1, min(limit, 200))
    return db.execute(select(Batch).order_by(Batch.created_at.desc()).limit(limit)).scalars().all()


def get_batch_jobs(db: Session, batch_id: int) -> list[Job]:
    return db.execute(select(Job).where(Job.batch_id == batch_id).order_by(Job.id)).scalars().all()


def update_batch_progress(db: Session, batch_id: int) -> Batch | None:
    batch = db.get(Batch, batch_id)
    if not batch:
        return None
    jobs = get_batch_jobs(db, batch_id)
    total = len(jobs)
    if total == 0:
        return batch
    completed = sum(1 for j in jobs if j.status == "completed")
    failed = sum(1 for j in jobs if j.status == "failed")
    canceled = sum(1 for j in jobs if j.status == "canceled")
    running = sum(1 for j in jobs if j.status in ("queued", "running", "paused"))

    batch.completed_items = completed
    batch.failed_items = failed
    batch.canceled_items = canceled
    batch.progress = (completed + failed + canceled) / total if total > 0 else 0.0

    if running == 0:
        if failed > 0 and completed == 0 and canceled == 0:
            batch.status = "failed"
        elif canceled == total:
            batch.status = "canceled"
        else:
            batch.status = "completed"
        batch.finished_at = utcnow()
    elif batch.status in ("queued",):
        batch.status = "running"
        if batch.started_at is None:
            batch.started_at = utcnow()

    db.commit()
    db.refresh(batch)
    return batch


def pause_batch(db: Session, batch_id: int) -> Batch | None:
    batch = db.get(Batch, batch_id)
    if not batch or batch.status not in ("running", "queued"):
        return batch
    batch.status = "paused"
    # Pause queued jobs
    for job in get_batch_jobs(db, batch_id):
        if job.status == "queued":
            job.status = "paused"
            job.message = "Pausado pelo usuário"
    db.commit()
    db.refresh(batch)
    return batch


def resume_batch(db: Session, batch_id: int) -> Batch | None:
    batch = db.get(Batch, batch_id)
    if not batch or batch.status != "paused":
        return batch
    batch.status = "running"
    for job in get_batch_jobs(db, batch_id):
        if job.status == "paused":
            job.status = "queued"
            job.message = "Retomado"
    db.commit()
    db.refresh(batch)
    return batch


def cancel_batch(db: Session, batch_id: int) -> Batch | None:
    batch = db.get(Batch, batch_id)
    if not batch:
        return None
    if batch.status in ("completed", "canceled"):
        return batch
    batch.status = "canceled"
    batch.finished_at = utcnow()
    for job in get_batch_jobs(db, batch_id):
        if job.status in ("queued", "paused", "running"):
            if job.status == "running":
                cancel_subprocesses(job.id)
            job.status = "canceled"
            job.message = "Cancelado pelo usuário"
            job.finished_at = utcnow()
    db.commit()
    db.refresh(batch)
    return batch


def recover_interrupted_batches(db: Session) -> int:
    """On startup, mark running batches/jobs as queued for recovery."""
    count = 0
    batches = db.execute(select(Batch).where(Batch.status.in_(["running", "paused"]))).scalars().all()
    for batch in batches:
        if batch.status == "running":
            batch.status = "queued"
            batch.started_at = None
            count += 1
        for job in get_batch_jobs(db, batch.id):
            if job.status == "running":
                job.status = "queued"
                job.started_at = None
                job.message = "Recuperado após reinício"
                job.progress = 0.0
                count += 1
    db.commit()
    return count


def get_system_resources() -> dict[str, Any]:
    """Get current system resource usage."""
    try:
        import psutil
    except ImportError:
        return {"cpu_percent": None, "ram_percent": None, "ram_used_gb": None, "ram_total_gb": None}

    cpu = psutil.cpu_percent(interval=0.1)
    mem = psutil.virtual_memory()
    return {
        "cpu_percent": round(cpu, 1),
        "ram_percent": round(mem.percent, 1),
        "ram_used_gb": round(mem.used / (1024 ** 3), 2),
        "ram_total_gb": round(mem.total / (1024 ** 3), 2),
        "ram_available_gb": round(mem.available / (1024 ** 3), 2),
    }


def get_storage_usage() -> dict[str, Any]:
    """Get storage usage for the storage directory."""
    import shutil
    try:
        usage = shutil.disk_usage(settings.resolved_storage_dir)
        return {
            "total_gb": round(usage.total / (1024 ** 3), 2),
            "used_gb": round(usage.used / (1024 ** 3), 2),
            "free_gb": round(usage.free / (1024 ** 3), 2),
            "percent": round(usage.used / usage.total * 100, 1),
        }
    except Exception:
        return {"total_gb": None, "used_gb": None, "free_gb": None, "percent": None}

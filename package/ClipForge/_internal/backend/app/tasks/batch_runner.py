from __future__ import annotations

import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.batch import Batch
from app.models.job import Job
from app.services import batch_service, job_service
from app.services.pipeline_service import run_generate_clips

logger = logging.getLogger("clipforge.batch")

_executor: ThreadPoolExecutor | None = None
_lock = threading.Lock()
_cancel_flags: dict[int, threading.Event] = {}


def get_executor(max_workers: int = 1) -> ThreadPoolExecutor:
    global _executor
    with _lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="clipforge-batch")
        return _executor


def _is_canceled(batch_id: int, job_id: int) -> bool:
    flag = _cancel_flags.get(job_id)
    if flag and flag.is_set():
        return True
    # Check DB
    db = SessionLocal()
    try:
        job = db.get(Job, job_id)
        batch = db.get(Batch, batch_id) if batch_id else None
        if job and job.status in ("canceled", "paused"):
            return True
        if batch and batch.status in ("canceled", "paused"):
            return True
    finally:
        db.close()
    return False


def process_batch(batch_id: int) -> None:
    """Process all jobs in a batch with concurrency control."""
    db = SessionLocal()
    try:
        batch = db.get(Batch, batch_id)
        if not batch:
            logger.error("Batch %s not found", batch_id)
            return

        batch.status = "running"
        if batch.started_at is None:
            batch.started_at = batch_service.utcnow()
        db.commit()

        jobs = batch_service.get_batch_jobs(db, batch_id)
        max_concurrent = batch.max_concurrent or settings.max_concurrent_jobs or 1
        ex = get_executor(max_workers=max_concurrent)

        def _run_job(job_id: int):
            jdb = SessionLocal()
            try:
                job = jdb.get(Job, job_id)
                if not job or job.status in ("canceled", "paused", "completed", "failed"):
                    return
                if _is_canceled(batch_id, job_id):
                    job_service.mark_canceled(jdb, job_id, "Cancelado antes do início")
                    return

                job.status = "running"
                job.started_at = batch_service.utcnow()
                job.message = "Iniciando processamento"
                jdb.commit()

                # Run the pipeline
                try:
                    run_generate_clips(jdb, job_id)
                except Exception as e:
                    logger.exception("Job %s failed", job_id)
                    job_service.mark_failed(jdb, job_id, str(e))

                # Update batch progress
                bdb = SessionLocal()
                try:
                    batch_service.update_batch_progress(bdb, batch_id)
                finally:
                    bdb.close()
            finally:
                jdb.close()

        # Submit all jobs
        futures = []
        for job in jobs:
            if job.status in ("canceled", "paused", "completed", "failed"):
                continue
            if _is_canceled(batch_id, job.id):
                job_service.mark_canceled(db, job.id, "Cancelado")
                continue
            _cancel_flags[job.id] = threading.Event()
            f = ex.submit(_run_job, job.id)
            futures.append(f)

        # Wait for all to complete
        for f in futures:
            try:
                f.result()
            except Exception:
                logger.exception("Job future failed")

        # Final progress update
        fdb = SessionLocal()
        try:
            batch_service.update_batch_progress(fdb, batch_id)
        finally:
            fdb.close()
    except Exception as e:
        logger.exception("Batch %s crashed", batch_id)
        try:
            edb = SessionLocal()
            batch = edb.get(Batch, batch_id)
            if batch:
                batch.status = "failed"
                batch.error = str(e)[:4000]
                batch.finished_at = batch_service.utcnow()
                edb.commit()
            edb.close()
        except Exception:
            pass
    finally:
        db.close()
        # Clean up cancel flags
        for job in jobs if 'jobs' in locals() else []:
            _cancel_flags.pop(job.id, None)


def submit_batch(batch_id: int) -> None:
    ex = get_executor(max_workers=settings.max_concurrent_jobs or 1)
    ex.submit(process_batch, batch_id)


def cancel_job_cooperative(job_id: int) -> bool:
    """Set cancel flag and terminate subprocesses."""
    flag = _cancel_flags.get(job_id)
    if flag:
        flag.set()
    count = batch_service.cancel_subprocesses(job_id)
    return count > 0


def recover_batches_on_startup() -> int:
    """Recover interrupted batches on startup."""
    db = SessionLocal()
    try:
        return batch_service.recover_interrupted_batches(db)
    finally:
        db.close()

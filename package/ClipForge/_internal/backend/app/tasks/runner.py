from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from app.core import cancellation
from app.core.logging_config import crash_report
from app.db.session import SessionLocal
from app.services.pipeline_service import run_generate_clips

logger = logging.getLogger("clipforge.tasks")

_executor: ThreadPoolExecutor | None = None
_lock = threading.Lock()


def get_executor(max_workers: int = 1) -> ThreadPoolExecutor:
    global _executor
    with _lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="clipforge-job")
        return _executor


def submit_generate_clips(job_id: int, max_workers: int = 1) -> None:
    ex = get_executor(max_workers=max_workers)

    def _run():
        cancellation.reset(job_id)
        db = SessionLocal()
        try:
            run_generate_clips(db, job_id)
        except Exception as exc:
            logger.exception("Unhandled error in job %s", job_id)
            path = crash_report(exc, context=f"job:{job_id}")
            if path:
                logger.error("Relatório de erro salvo em %s", path)
        finally:
            db.close()
            cancellation.forget(job_id)

    ex.submit(_run)

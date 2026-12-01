from __future__ import annotations

import logging
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import routes_ai, routes_batch, routes_clips, routes_editor, routes_face, routes_health, routes_import, routes_jobs, routes_live, routes_media, routes_presets, routes_projects, routes_publish, routes_settings, routes_social, routes_subtitles, routes_transcripts, routes_videos
from app.core.config import settings
from app.db.session import Base, engine

from app.core.logging_config import configure_logging  # noqa: E402

configure_logging()
logger = logging.getLogger("clipforge")


def _run_migrations(engine):
    """Add missing columns to existing tables (simple migration for SQLite)."""
    from sqlalchemy import text

    # Use raw SQL to check and add columns (more reliable than inspector caching)
    with engine.connect() as conn:
        # jobs table: add batch_id if missing
        try:
            result = conn.execute(text("PRAGMA table_info(jobs)"))
            columns = [row[1] for row in result.fetchall()]
            if "batch_id" not in columns:
                conn.execute(text("ALTER TABLE jobs ADD COLUMN batch_id INTEGER"))
                conn.commit()
        except Exception as e:
            # Table might not exist yet
            pass

        # videos table: add thumbnail_path if missing
        try:
            result = conn.execute(text("PRAGMA table_info(videos)"))
            columns = [row[1] for row in result.fetchall()]
            if "thumbnail_path" not in columns:
                conn.execute(text("ALTER TABLE videos ADD COLUMN thumbnail_path TEXT"))
                conn.commit()
        except Exception:
            pass

        # live_sessions table might not exist yet (created by create_all)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    Base.metadata.create_all(bind=engine)
    # Simple migration: add missing columns to existing tables
    _run_migrations(engine)
    # Recover interrupted batches on startup
    try:
        from app.tasks.batch_runner import recover_batches_on_startup

        recovered = recover_batches_on_startup()
        if recovered:
            logger.info("Recovered %d interrupted batch items", recovered)
    except Exception as e:
        logger.warning("Batch recovery failed: %s", e)
    # Background scheduler for due publish jobs
    def _publish_worker():
        from app.db.session import SessionLocal
        from app.models.publish_job import PublishJob
        from app.services import publish_service
        while True:
            try:
                db = SessionLocal()
                try:
                    from datetime import datetime
                    now = datetime.now()
                    due = db.query(PublishJob).filter(
                        PublishJob.status == "queued",
                        PublishJob.scheduled_at.isnot(None),
                        PublishJob.scheduled_at <= now,
                    ).all()
                    for j in due:
                        try:
                            publish_service.process_publish(db, j.id)
                        except Exception as e:
                            logger.warning("Publish job %s failed: %s", j.id, e)
                finally:
                    db.close()
            except Exception as e:
                logger.warning("Publish scheduler error: %s", e)
            time.sleep(60)

    t = threading.Thread(target=_publish_worker, daemon=True, name="publish-scheduler")
    t.start()
    logger.info("%s starting on %s:%s", settings.app_name, settings.host, settings.port)
    logger.info("Storage: %s", settings.resolved_storage_dir)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(routes_health.router, prefix="/api", tags=["health"])
    app.include_router(routes_import.router, prefix="/api", tags=["import"])
    app.include_router(routes_batch.router, prefix="/api", tags=["batch"])
    app.include_router(routes_live.router, prefix="/api", tags=["live"])
    app.include_router(routes_settings.router, prefix="/api", tags=["settings"])
    app.include_router(routes_social.router, prefix="/api", tags=["social"])
    app.include_router(routes_ai.router, prefix="/api", tags=["ai"])
    app.include_router(routes_projects.router, prefix="/api", tags=["projects"])
    app.include_router(routes_videos.router, prefix="/api", tags=["videos"])
    app.include_router(routes_transcripts.router, prefix="/api", tags=["transcripts"])
    app.include_router(routes_jobs.router, prefix="/api", tags=["jobs"])
    app.include_router(routes_clips.router, prefix="/api", tags=["clips"])
    app.include_router(routes_editor.router, prefix="/api", tags=["editor"])
    app.include_router(routes_face.router, prefix="/api", tags=["face"])
    app.include_router(routes_subtitles.router, prefix="/api", tags=["subtitles"])
    app.include_router(routes_presets.router, prefix="/api", tags=["presets"])
    app.include_router(routes_publish.router, prefix="/api", tags=["publish"])
    app.include_router(routes_media.router, prefix="/api", tags=["media"])

    dist = settings.frontend_dir / "dist"
    if dist.exists():
        assets = dist / "assets"
        if assets.exists():
            app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

        @app.get("/{full_path:path}")
        def spa_fallback(full_path: str):
            if full_path.startswith("api/"):
                from fastapi import HTTPException

                raise HTTPException(status_code=404, detail="Not found")
            file_path = dist / full_path
            if full_path and file_path.exists() and file_path.is_file():
                return FileResponse(str(file_path))
            return FileResponse(str(dist / "index.html"))

    return app


app = create_app()

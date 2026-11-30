from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import routes_ai, routes_clips, routes_face, routes_health, routes_import, routes_jobs, routes_media, routes_projects, routes_settings, routes_social, routes_subtitles, routes_transcripts, routes_videos
from app.core.config import settings
from app.db.session import Base, engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("clipforge")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    Base.metadata.create_all(bind=engine)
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
    app.include_router(routes_settings.router, prefix="/api", tags=["settings"])
    app.include_router(routes_social.router, prefix="/api", tags=["social"])
    app.include_router(routes_ai.router, prefix="/api", tags=["ai"])
    app.include_router(routes_projects.router, prefix="/api", tags=["projects"])
    app.include_router(routes_videos.router, prefix="/api", tags=["videos"])
    app.include_router(routes_transcripts.router, prefix="/api", tags=["transcripts"])
    app.include_router(routes_jobs.router, prefix="/api", tags=["jobs"])
    app.include_router(routes_clips.router, prefix="/api", tags=["clips"])
    app.include_router(routes_face.router, prefix="/api", tags=["face"])
    app.include_router(routes_subtitles.router, prefix="/api", tags=["subtitles"])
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

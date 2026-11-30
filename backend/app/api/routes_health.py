from __future__ import annotations

import shutil
from fastapi import APIRouter

from app.core.config import settings
from app.core.version import get_version

router = APIRouter()


@router.get("/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": get_version(),
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "ffprobe": bool(shutil.which("ffprobe")),
        "storage_dir": str(settings.resolved_storage_dir),
    }


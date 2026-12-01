from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core.config import settings
from app.services.storage_service import ensure_within

router = APIRouter()


@router.get("/media/file")
def get_media_file(path: str):
    base = settings.resolved_storage_dir
    try:
        p = ensure_within(base, Path(path))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid path")
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(p))

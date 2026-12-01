from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query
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


@router.delete("/media/file")
def delete_media_file(path: str = Query(...)):
    base = settings.resolved_storage_dir
    try:
        p = ensure_within(base, Path(path))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid path")
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    try:
        p.unlink()
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Falha ao excluir: {e}")
    return {"deleted": True, "path": path}
def list_media_library():
    """Lista arquivos de mídia armazenados localmente."""
    base = settings.resolved_storage_dir
    items = []
    video_ext = {".mp4", ".mov", ".mkv", ".webm", ".avi"}
    image_ext = {".jpg", ".jpeg", ".png", ".webp"}
    audio_ext = {".mp3", ".wav", ".aac", ".m4a"}
    for p in base.rglob("*"):
        if not p.is_file():
            continue
        try:
            ensure_within(base, p)
        except Exception:
            continue
        suf = p.suffix.lower()
        kind = "other"
        if suf in video_ext:
            kind = "video"
        elif suf in image_ext:
            kind = "image"
        elif suf in audio_ext:
            kind = "audio"
        try:
            st = p.stat()
        except OSError:
            continue
        rel = p.relative_to(base).as_posix()
        items.append({
            "path": rel,
            "size": st.st_size,
            "modified": st.st_mtime,
            "kind": kind,
            "url": f"/api/media/file?path={quote(rel)}",
        })
    items.sort(key=lambda x: x["modified"], reverse=True)
    return {"items": items[:500], "total": len(items)}

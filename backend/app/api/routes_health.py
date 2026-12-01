from __future__ import annotations

import re
import shutil
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.logging_config import clear_crash_reports, list_crash_reports, log_dir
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


@router.get("/system/whats-new")
def whats_new():
    """Return the most recent changelog entries bundled with the app."""
    import sys
    from pathlib import Path

    candidates = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "CHANGELOG.md")
    candidates.append(settings.root_dir / "CHANGELOG.md")
    text = ""
    for path in candidates:
        try:
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                break
        except Exception:
            continue
    entries = []
    for block in re.split(r"(?m)^##\s+", text)[1:]:
        lines = block.strip().splitlines()
        if not lines:
            continue
        entries.append({"version": lines[0].strip(), "body": "\n".join(lines[1:]).strip()})
        if len(entries) >= 3:
            break
    return {"entries": entries}


@router.get("/system/crash-reports")
def crash_reports():
    return {"reports": list_crash_reports()}


@router.get("/system/crash-reports/{name}")
def download_crash_report(name: str):
    if not re.fullmatch(r"crash-\d{8}T\d{6}Z\.json", name):
        raise HTTPException(status_code=400, detail="Nome de relatório inválido")
    path = log_dir() / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Relatório não encontrado")
    return FileResponse(str(path), filename=name)


@router.delete("/system/crash-reports")
def delete_crash_reports():
    return {"removed": clear_crash_reports()}


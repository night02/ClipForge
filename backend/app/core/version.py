from __future__ import annotations

from pathlib import Path
from app.core.config import settings


def get_version() -> str:
    p = settings.root_dir / "VERSION"
    try:
        return p.read_text(encoding="utf-8").strip()
    except Exception:
        return "0.0.0"

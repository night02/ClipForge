from __future__ import annotations

import sys
from pathlib import Path
from app.core.config import settings


def get_version() -> str:
    # When frozen by PyInstaller, VERSION is in the temp extraction dir (_MEIPASS)
    candidates = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "VERSION")
    candidates.append(settings.root_dir / "VERSION")
    for p in candidates:
        try:
            if p.exists():
                return p.read_text(encoding="utf-8").strip()
        except Exception:
            continue
    return "0.0.0"

from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

from app.core.config import settings


SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(name: str) -> str:
    name = name.strip().replace(" ", "_")
    name = SAFE_NAME_RE.sub("", name)
    name = name.lstrip(".")
    return name[:180] or f"file-{uuid4().hex[:8]}"


def ensure_within(base: Path, target: Path) -> Path:
    base_r = base.resolve()
    target_r = target.resolve()
    if base_r != target_r and base_r not in target_r.parents:
        raise ValueError("Invalid path")
    return target_r


def storage_path(*parts: str) -> Path:
    base = settings.resolved_storage_dir
    p = base.joinpath(*parts)
    p.parent.mkdir(parents=True, exist_ok=True)
    return ensure_within(base, p)


def unique_path(directory: Path, filename: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    safe = sanitize_filename(filename)
    p = directory / safe
    if not p.exists():
        return ensure_within(settings.resolved_storage_dir, p)
    stem, suf = p.stem, p.suffix
    for _ in range(1000):
        cand = directory / f"{stem}-{uuid4().hex[:8]}{suf}"
        if not cand.exists():
            return ensure_within(settings.resolved_storage_dir, cand)
    raise RuntimeError("Could not allocate unique filename")

"""Centralized logging with rotation and secret redaction.

All logs stay on this machine: ``%LOCALAPPDATA%\\ClipForge\\logs``. No telemetry
is transmitted. Handlers are installed once, even if create_app() is called
multiple times (tests).
"""
from __future__ import annotations

import json
import logging
import os
import re
import traceback
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.config import settings

_SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key[\"'=:\s]+)([^\s,&\"']+)"),
    re.compile(r"(?i)(authorization[\"'=:\s]+bearer\s+)([^\s,&\"']+)"),
    re.compile(r"(?i)(x-api-key[\"'=:\s]+)([^\s,&\"']+)"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"),
]
_configured = False


def log_dir() -> Path:
    return settings.root_dir / "logs"


def _redact(text: str) -> str:
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub(lambda m: m.group(1) + "***REDACTED***" if m.lastindex else "***REDACTED***", text)
    return text


class RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            if isinstance(record.msg, str):
                record.msg = _redact(record.msg)
            if record.args:
                new_args = []
                for a in record.args:
                    if isinstance(a, str):
                        new_args.append(_redact(a))
                    else:
                        new_args.append(a)
                record.args = tuple(new_args)
            if record.exc_info:
                record.exc_text = _redact("".join(traceback.format_exception(*record.exc_info)))
                record.exc_info = None
        except Exception:
            pass
        return True


def configure_logging() -> Path:
    global _configured
    directory = log_dir()
    directory.mkdir(parents=True, exist_ok=True)
    if _configured:
        return directory / "clipforge.log"

    level_name = os.environ.get("CLIPFORGE_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"
    )
    redactor = RedactionFilter()

    file_handler = RotatingFileHandler(
        directory / "clipforge.log", maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redactor)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.addFilter(RedactionFilter())

    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(file_handler)
    root.addHandler(console)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    _configured = True
    return directory / "clipforge.log"


def crash_report(exc: BaseException, context: str | None = None) -> Path | None:
    """Write a local crash report. Never sends data over the network."""
    try:
        directory = log_dir()
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = directory / f"crash-{stamp}.json"
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "app": "ClipForge",
            "version": _version(),
            "context": context,
            "exception": _redact(f"{type(exc).__name__}: {exc}"),
            "traceback": _redact("".join(traceback.format_exception(type(exc), exc, exc.__traceback__))),
            "platform": os.name,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
    except Exception:
        return None


def _version() -> str:
    try:
        from app.core.version import get_version
        return get_version()
    except Exception:
        return "unknown"


def list_crash_reports() -> list[dict[str, str]]:
    directory = log_dir()
    if not directory.exists():
        return []
    return [
        {"name": p.name, "created_at": datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()}
        for p in sorted(directory.glob("crash-*.json"), reverse=True)
    ]


def clear_crash_reports() -> int:
    count = 0
    for p in log_dir().glob("crash-*.json"):
        try:
            p.unlink()
            count += 1
        except Exception:
            pass
    return count

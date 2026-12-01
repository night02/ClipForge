from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings

# Concurrency control
MAX_CONCURRENT_CAPTURES = 2
_capture_semaphore = threading.Semaphore(MAX_CONCURRENT_CAPTURES)


class LiveCaptureError(RuntimeError):
    pass


# Track active capture processes
_active_captures: dict[int, subprocess.Popen] = {}
_capture_stderr: dict[int, str] = {}
_capture_lock = threading.Lock()


def _read_stderr(session_id: int, proc: subprocess.Popen):
    """Read stderr in background to prevent buffer deadlock and capture errors."""
    try:
        stderr_data = proc.stderr.read() if proc.stderr else b""
        text = stderr_data.decode("utf-8", errors="replace")
        with _capture_lock:
            _capture_stderr[session_id] = text
    except Exception:
        pass


def get_active_capture_count() -> int:
    with _capture_lock:
        return sum(1 for p in _active_captures.values() if p.poll() is None)


def can_start_capture() -> bool:
    return get_active_capture_count() < MAX_CONCURRENT_CAPTURES


def start_capture(session_id: int, source_url: str, output_dir: Path, *, segment_duration: int = 30) -> subprocess.Popen:
    """Start FFmpeg capture of a live stream. Returns the process."""
    if not can_start_capture():
        raise LiveCaptureError(
            f"Limite de capturas simultâneas atingido ({MAX_CONCURRENT_CAPTURES}). "
            "Pare uma captura antes de iniciar outra."
        )

    # Extract direct stream URL using yt-dlp (needed for Twitch/YouTube)
    try:
        stream_url = get_stream_url(source_url)
    except Exception:
        stream_url = source_url

    output_dir.mkdir(parents=True, exist_ok=True)
    segment_pattern = str(output_dir / "segment_%04d.ts")

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", stream_url,
        "-c", "copy",
        "-f", "segment",
        "-segment_time", str(segment_duration),
        "-reset_timestamps", "1",
        "-strftime", "0",
        segment_pattern,
    ]

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except FileNotFoundError as e:
        raise LiveCaptureError(f"FFmpeg não encontrado: {e}") from e
    except Exception as e:
        raise LiveCaptureError(f"Falha ao iniciar captura: {e}") from e

    # Start stderr reader thread to prevent buffer deadlock
    t = threading.Thread(target=_read_stderr, args=(session_id, proc), daemon=True)
    t.start()

    with _capture_lock:
        _active_captures[session_id] = proc

    return proc


def stop_capture(session_id: int) -> bool:
    """Stop a live capture. Returns True if stopped."""
    with _capture_lock:
        proc = _active_captures.pop(session_id, None)

    if proc is None:
        return False

    try:
        proc.terminate()
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
            proc.wait(timeout=5)
        except Exception:
            pass
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    return True


def is_capturing(session_id: int) -> bool:
    with _capture_lock:
        proc = _active_captures.get(session_id)
    if proc is None:
        return False
    return proc.poll() is None


def get_capture_pid(session_id: int) -> int | None:
    with _capture_lock:
        proc = _active_captures.get(session_id)
    if proc is None:
        return None
    return proc.pid


def get_capture_stderr(session_id: int) -> str:
    with _capture_lock:
        return _capture_stderr.get(session_id, "")


def get_capture_stats(session_id: int) -> dict[str, Any]:
    """Get resource usage stats for a capture process."""
    with _capture_lock:
        proc = _active_captures.get(session_id)
    if proc is None or proc.poll() is not None:
        return {"active": False, "pid": None, "cpu_percent": None, "memory_mb": None}

    try:
        import psutil
        p = psutil.Process(proc.pid)
        return {
            "active": True,
            "pid": proc.pid,
            "cpu_percent": round(p.cpu_percent(interval=0.1), 1),
            "memory_mb": round(p.memory_info().rss / (1024 * 1024), 1),
            "status": p.status(),
        }
    except Exception:
        return {"active": True, "pid": proc.pid, "cpu_percent": None, "memory_mb": None}


def get_all_capture_stats() -> dict[str, Any]:
    """Get stats for all active captures."""
    with _capture_lock:
        session_ids = list(_active_captures.keys())
    stats = {}
    for sid in session_ids:
        stats[sid] = get_capture_stats(sid)
    return {
        "active_count": len(session_ids),
        "max_concurrent": MAX_CONCURRENT_CAPTURES,
        "sessions": stats,
    }


def list_segments(output_dir: Path) -> list[Path]:
    """List captured segment files sorted by creation time."""
    if not output_dir.exists():
        return []
    segments = sorted(output_dir.glob("segment_*.ts"), key=lambda p: p.stat().st_mtime)
    return segments


def cleanup_old_segments(output_dir: Path, max_segments: int) -> int:
    """Remove oldest segments to maintain circular buffer. Returns count removed."""
    segments = list_segments(output_dir)
    if len(segments) <= max_segments:
        return 0
    to_remove = segments[: len(segments) - max_segments]
    removed = 0
    for seg in to_remove:
        try:
            seg.unlink()
            removed += 1
        except Exception:
            pass
    return removed


def merge_segments(output_dir: Path, output_path: Path) -> Path | None:
    """Merge all segments into a single file."""
    segments = list_segments(output_dir)
    if not segments:
        return None

    concat_file = output_dir / "concat_list.txt"
    with concat_file.open("w", encoding="utf-8") as f:
        for seg in segments:
            f.write(f"file '{seg.name}'\n")

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_file),
        "-c", "copy",
        str(output_path),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd=str(output_dir))
    try:
        concat_file.unlink(missing_ok=True)
    except Exception:
        pass

    if p.returncode != 0:
        raise LiveCaptureError(f"Falha ao mesclar segmentos: {p.stderr[-200:]}")
    return output_path


def get_stream_url(source_url: str) -> str:
    """Extract the actual stream URL using yt-dlp (needed for Twitch/YouTube)."""
    import yt_dlp

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "format": "best",
        "retries": 3,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(source_url, download=False)
    except Exception as e:
        raise LiveCaptureError(f"Falha ao obter URL do stream: {e}") from e

    if not info:
        raise LiveCaptureError("Não foi possível obter informações do stream.")

    # Get the direct stream URL
    url = info.get("url")
    if not url:
        # Try formats
        formats = info.get("formats", [])
        for f in reversed(formats):
            if f.get("url") and f.get("protocol", "").startswith("http"):
                url = f["url"]
                break
    if not url:
        # Fallback to original URL
        url = source_url

    return url


def get_stream_info(source_url: str) -> dict[str, Any]:
    """Get stream info without downloading."""
    import yt_dlp

    ydl_opts = {"quiet": True, "no_warnings": True, "skip_download": True, "retries": 3}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(source_url, download=False)
    except Exception as e:
        raise LiveCaptureError(f"Falha ao obter info do stream: {e}") from e

    if not info:
        raise LiveCaptureError("Não foi possível obter informações do stream.")

    return {
        "title": info.get("title", "Live"),
        "is_live": bool(info.get("is_live")),
        "platform": _detect_platform(source_url),
        "thumbnail": info.get("thumbnail"),
        "uploader": info.get("uploader") or info.get("channel"),
    }


def _detect_platform(url: str) -> str:
    url_lower = url.lower()
    if "twitch" in url_lower:
        return "twitch"
    if "youtube" in url_lower or "youtu.be" in url_lower:
        return "youtube"
    if "kick" in url_lower:
        return "kick"
    return "generic"

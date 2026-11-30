from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any


class FFmpegError(RuntimeError):
    pass


def _run(cmd: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError as e:
        raise FFmpegError(f"Executable not found: {cmd[0]}") from e
    except subprocess.TimeoutExpired as e:
        raise FFmpegError(f"Command timed out: {cmd[0]}") from e


def ffprobe_json(path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    p = _run(cmd, timeout=60)
    if p.returncode != 0:
        raise FFmpegError(p.stderr.strip() or "ffprobe failed")
    try:
        return json.loads(p.stdout or "{}")
    except json.JSONDecodeError as e:
        raise FFmpegError("Invalid ffprobe JSON") from e


def extract_media_info(path: Path) -> dict[str, Any]:
    data = ffprobe_json(path)
    streams = data.get("streams", [])
    fmt = data.get("format", {})
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = None
    try:
        if fmt.get("duration") is not None:
            duration = float(fmt["duration"])
        elif v and v.get("duration") is not None:
            duration = float(v["duration"])
    except Exception:
        duration = None
    fps = None
    if v and v.get("r_frame_rate"):
        num, den = v["r_frame_rate"].split("/")
        try:
            fps = float(num) / float(den) if float(den) else None
        except Exception:
            fps = None
    return {
        "duration_sec": duration,
        "width": v.get("width") if v else None,
        "height": v.get("height") if v else None,
        "fps": fps,
        "has_audio": bool(a),
        "format": fmt.get("format_name"),
        "size_bytes": int(fmt["size"]) if fmt.get("size") else None,
    }

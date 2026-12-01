from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import settings
from app.services.transcription_service import transcribe_video
from app.models.video import VideoAsset


def analyze_audio_intensity(audio_path: str | Path, chunk_duration: float = 5.0) -> list[dict[str, Any]]:
    """Analyze audio intensity in chunks. Returns list of {start, end, rms, peak}."""
    from app.services.local_selection_service import read_audio_pcm

    sample_rate = 16000
    data = read_audio_pcm(audio_path, sample_rate=sample_rate)
    if data is None or data.size == 0:
        return []

    chunk_samples = max(1, int(chunk_duration * sample_rate))
    total_sec = len(data) / sample_rate
    results = []
    for i in range(0, len(data), chunk_samples):
        chunk = data[i:i + chunk_samples]
        if len(chunk) == 0:
            continue
        rms = float(np.sqrt(np.mean(chunk ** 2)))
        peak = float(np.max(np.abs(chunk)))
        results.append({
            "start": round(i / sample_rate, 2),
            "end": round(min((i + len(chunk)) / sample_rate, total_sec), 2),
            "rms": round(rms, 4),
            "peak": round(peak, 4),
        })
    return results


def detect_moments(intensity_data: list[dict[str, Any]], threshold_percentile: float = 75) -> list[dict[str, Any]]:
    """Detect interesting moments based on audio intensity peaks."""
    if not intensity_data:
        return []

    rms_values = [d["rms"] for d in intensity_data]
    threshold = np.percentile(rms_values, threshold_percentile)

    moments = []
    for i, d in enumerate(intensity_data):
        if d["rms"] >= threshold:
            # Check if this is a peak (higher than neighbors)
            is_peak = True
            if i > 0 and intensity_data[i - 1]["rms"] > d["rms"]:
                is_peak = False
            if i < len(intensity_data) - 1 and intensity_data[i + 1]["rms"] > d["rms"]:
                is_peak = False
            if is_peak:
                moments.append({
                    "time": d["start"],
                    "end": d["end"],
                    "intensity": d["rms"],
                    "type": "audio_peak",
                })
    return moments


def extract_audio_chunk(video_path: str | Path, output_path: str | Path, start: float, duration: float) -> Path | None:
    """Extract an audio chunk from a video file."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(start),
        "-t", str(duration),
        "-i", str(video_path),
        "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
        str(output),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if p.returncode != 0 or not output.exists():
        return None
    return output


def suggest_clips_from_moments(
    moments: list[dict[str, Any]],
    transcript_text: str | None = None,
    min_duration: float = 15.0,
    max_duration: float = 60.0,
    max_clips: int = 10,
) -> list[dict[str, Any]]:
    """Suggest clip segments from detected moments."""
    if not moments:
        return []

    clips = []
    for m in moments[:max_clips]:
        start = max(0, m["time"] - 5)  # 5s before peak
        end = min(m["time"] + max_duration - 5, m["time"] + max_duration)
        if end - start < min_duration:
            end = start + min_duration
        clips.append({
            "start_sec": round(start, 2),
            "end_sec": round(end, 2),
            "title": f"Momento detectado ({m['type']})",
            "description": f"Pico de áudio detectado em {m['time']:.1f}s",
            "category": "live_moment",
            "rationale": f"Intensidade de áudio: {m['intensity']:.4f}",
            "score": min(100, int(m["intensity"] * 1000)),
            "transcript_text": "",
        })

    # Deduplicate overlapping clips
    clips.sort(key=lambda c: c["start_sec"])
    filtered = []
    for c in clips:
        if filtered and c["start_sec"] < filtered[-1]["end_sec"]:
            continue
        filtered.append(c)

    return filtered[:max_clips]

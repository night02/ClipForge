from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import settings


class DiarizationError(RuntimeError):
    pass


def _extract_audio_features(audio_path: str | Path, segment_start: float, segment_end: float) -> dict[str, float]:
    """Extract simple audio features for a time segment."""
    try:
        import librosa
    except ImportError:
        # Fallback: use basic numpy-based features
        return _extract_basic_features(audio_path, segment_start, segment_end)

    try:
        y, sr = librosa.load(str(audio_path), sr=16000, offset=segment_start, duration=segment_end - segment_start)
        if len(y) == 0:
            return {"energy": 0.0, "pitch": 0.0, "zcr": 0.0}

        energy = float(np.sqrt(np.mean(y ** 2)))
        zcr = float(np.mean(librosa.feature.zero_crossing_rate(y)))
        # Pitch estimation
        pitches, magnitudes = librosa.piptrack(y=y, sr=sr)
        pitch = 0.0
        if pitches.size > 0:
            pitch_indices = magnitudes.argmax(axis=0)
            pitch_values = pitches[pitch_indices, np.arange(pitches.shape[1])]
            valid_pitches = pitch_values[pitch_values > 0]
            if len(valid_pitches) > 0:
                pitch = float(np.median(valid_pitches))

        return {"energy": energy, "pitch": pitch, "zcr": zcr}
    except Exception:
        return _extract_basic_features(audio_path, segment_start, segment_end)


def _extract_basic_features(audio_path: str | Path, segment_start: float, segment_end: float) -> dict[str, float]:
    """Basic feature extraction without librosa."""
    try:
        import soundfile as sf
    except ImportError:
        return {"energy": 0.0, "pitch": 0.0, "zcr": 0.0}

    try:
        data, sr = sf.read(str(audio_path), start=int(segment_start * 16000) if False else None)
        # soundfile doesn't support offset easily; read full and slice
        data, sr = sf.read(str(audio_path))
        start_idx = int(segment_start * sr)
        end_idx = int(segment_end * sr)
        segment = data[start_idx:end_idx] if data.ndim == 1 else data[start_idx:end_idx, 0]

        if len(segment) == 0:
            return {"energy": 0.0, "pitch": 0.0, "zcr": 0.0}

        energy = float(np.sqrt(np.mean(segment ** 2)))
        zcr = float(np.mean(np.abs(np.diff(np.sign(segment)))) / 2)
        return {"energy": energy, "pitch": 0.0, "zcr": zcr}
    except Exception:
        return {"energy": 0.0, "pitch": 0.0, "zcr": 0.0}


def diarize_segments(
    segments: list[dict[str, Any]],
    audio_path: str | Path | None = None,
    num_speakers: int | None = None,
) -> list[dict[str, Any]]:
    """Assign speaker labels to transcript segments.

    Uses audio feature clustering if audio_path is provided,
    otherwise uses heuristic based on pauses and text patterns.

    Returns segments with 'speaker' field added.
    """
    if not segments:
        return segments

    # If no audio, use heuristic: speaker changes on long pauses
    if audio_path is None or not Path(audio_path).exists():
        return _heuristic_diarization(segments)

    # Extract features for each segment
    features = []
    for seg in segments:
        feat = _extract_audio_features(audio_path, seg["start"], seg["end"])
        features.append(feat)

    # Cluster features to assign speakers
    return _cluster_speakers(segments, features, num_speakers)


def _heuristic_diarization(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Simple heuristic: speaker changes on pauses > 1.5s."""
    result = []
    current_speaker = 0
    prev_end = 0.0

    for seg in segments:
        gap = seg["start"] - prev_end
        if gap > 1.5 and len(result) > 0:
            current_speaker = 1 - current_speaker  # toggle between 2 speakers
        result.append({**seg, "speaker": f"Falante {current_speaker + 1}"})
        prev_end = seg["end"]

    return result


def _cluster_speakers(
    segments: list[dict[str, Any]],
    features: list[dict[str, float]],
    num_speakers: int | None = None,
) -> list[dict[str, Any]]:
    """Cluster segments by audio features to assign speakers."""
    if len(segments) < 2:
        return [{**s, "speaker": "Falante 1"} for s in segments]

    # Build feature vectors
    vecs = np.array([[f["energy"], f["pitch"], f["zcr"]] for f in features])
    # Normalize
    means = vecs.mean(axis=0)
    stds = vecs.std(axis=0) + 1e-8
    vecs_norm = (vecs - means) / stds

    # Determine number of speakers
    if num_speakers is None:
        # Heuristic: 2 speakers if variance is high, else 1
        if vecs_norm.std() > 0.5:
            num_speakers = 2
        else:
            num_speakers = 1

    num_speakers = max(1, min(num_speakers, 4))

    if num_speakers == 1:
        return [{**s, "speaker": "Falante 1"} for s in segments]

    # Simple k-means clustering
    labels = _kmeans(vecs_norm, num_speakers)

    result = []
    for i, seg in enumerate(segments):
        speaker_idx = int(labels[i])
        result.append({**seg, "speaker": f"Falante {speaker_idx + 1}"})

    return result


def _kmeans(data: np.ndarray, k: int, max_iters: int = 100) -> np.ndarray:
    """Simple k-means clustering."""
    n = data.shape[0]
    # Initialize centroids randomly
    rng = np.random.default_rng(42)
    indices = rng.choice(n, size=k, replace=False)
    centroids = data[indices].copy()

    labels = np.zeros(n, dtype=int)
    for _ in range(max_iters):
        # Assign
        for i in range(n):
            dists = np.sum((centroids - data[i]) ** 2, axis=1)
            labels[i] = np.argmin(dists)
        # Update
        new_centroids = centroids.copy()
        for j in range(k):
            mask = labels == j
            if mask.sum() > 0:
                new_centroids[j] = data[mask].mean(axis=0)
        if np.allclose(centroids, new_centroids):
            break
        centroids = new_centroids

    return labels


def extract_audio_from_video(video_path: str | Path, output_path: str | Path) -> Path:
    """Extract audio from video using FFmpeg."""
    import subprocess

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_path),
        "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
        str(output),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if p.returncode != 0:
        raise DiarizationError(f"Falha ao extrair áudio: {p.stderr[-200:]}")
    return output

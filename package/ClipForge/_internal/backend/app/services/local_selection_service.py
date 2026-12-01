"""Local (offline) clip selection.

Used when no AI provider is configured, or as a fallback when the AI call fails.
Two independent signals are combined:

1. Transcript analysis: groups whisper segments into windows and scores them by
   hook keywords, questions, exclamations, numbers and speech density.
2. Audio energy analysis: decodes the audio with FFmpeg (no extra dependency)
   and scores loud/energetic windows, which works even for videos without speech.

Everything here is deterministic and runs fully offline - no fake data.
"""

from __future__ import annotations

import logging
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Iterable

import numpy as np

logger = logging.getLogger("clipforge.local_selection")

# Keyword scoring: viral hooks / emotional language (PT + EN).
_HOOK_WORDS = [
    # Portuguese
    "incrível", "inacreditável", "absurdo", "louco", "insano", "segredo",
    "ninguém", "nunca", "sempre", "melhor", "pior", "erro", "verdade",
    "atenção", "olha", "veja", "imagina", "descobri", "aprendi", "dica",
    "importante", "cuidado", "problema", "solução", "funciona", "dinheiro",
    "grátis", "rápido", "fácil", "difícil", "medo", "engraçado", "hilário",
    # English
    "incredible", "unbelievable", "insane", "crazy", "secret", "nobody",
    "never", "always", "best", "worst", "mistake", "truth", "look", "watch",
    "imagine", "found", "learned", "tip", "important", "careful", "problem",
    "solution", "works", "money", "free", "fast", "easy", "hard", "scared",
    "funny", "hilarious", "actually", "literally", "huge", "wow",
]

_POSITIVE_WORDS = [
    "great", "awesome", "amazing", "perfect", "love", "win", "success",
    "ótimo", "incrível", "perfeito", "amo", "vitória", "sucesso", "top",
]

_NEGATIVE_WORDS = [
    "bad", "terrible", "hate", "fail", "lost", "problem", "wrong",
    "ruim", "terrível", "odeio", "falha", "perdi", "problema", "errado",
]

_WORD_RE = re.compile(r"[0-9A-Za-zÀ-ÿ']+")


def _normalize(text: str) -> str:
    return text.lower().strip()


def _count_words(text: str) -> int:
    return len(_WORD_RE.findall(text))


def _keyword_hits(text: str, words: Iterable[str]) -> int:
    low = _normalize(text)
    hits = 0
    for w in words:
        if w in low:
            hits += 1
    return hits


def _score_window_text(text: str, duration: float) -> float:
    """Score a candidate window's transcript text (0-100)."""
    if not text.strip() or duration <= 0:
        return 0.0

    words = _count_words(text)
    wps = words / max(duration, 0.1)  # words per second

    score = 35.0
    score += min(20.0, _keyword_hits(text, _HOOK_WORDS) * 5.0)
    score += min(10.0, _keyword_hits(text, _POSITIVE_WORDS) * 3.0)
    score += min(10.0, _keyword_hits(text, _NEGATIVE_WORDS) * 3.0)

    # Questions and exclamations signal engagement.
    score += min(10.0, text.count("?") * 4.0)
    score += min(10.0, text.count("!") * 2.0)

    # Numbers and prices often make a clip concrete.
    if re.search(r"\d", text):
        score += 3.0

    # Natural speaking pace (about 2-4 words/second) is ideal.
    if 1.5 <= wps <= 4.5:
        score += 6.0
    elif wps < 0.8:
        score -= 10.0

    # Penalize windows that are mostly silence/filler.
    if words < 5:
        score -= 15.0

    return max(0.0, min(100.0, score))


def _title_from_text(text: str, fallback: str = "Corte sugerido") -> str:
    clean = " ".join(text.split())
    if not clean:
        return fallback
    if len(clean) > 70:
        clean = clean[:67].rstrip() + "..."
    return clean


def _overlaps(a_start: float, a_end: float, b_start: float, b_end: float) -> bool:
    inter = min(a_end, b_end) - max(a_start, b_start)
    if inter <= 0:
        return False
    shorter = min(a_end - a_start, b_end - b_start)
    return shorter > 0 and inter / shorter > 0.5


def _dedupe(clips: list[dict[str, Any]]) -> list[dict[str, Any]]:
    clips = sorted(clips, key=lambda c: c["score"], reverse=True)
    kept: list[dict[str, Any]] = []
    for c in clips:
        if any(_overlaps(c["start_sec"], c["end_sec"], k["start_sec"], k["end_sec"]) for k in kept):
            continue
        kept.append(c)
    return kept


def suggest_clips_by_transcript(
    segments: list[Any],
    *,
    video_duration: float,
    max_clips: int = 5,
    min_dur: float = 15.0,
    max_dur: float = 60.0,
) -> list[dict[str, Any]]:
    """Build and score candidate windows from transcript segments."""
    segs = [
        {"start": float(s.start_sec), "end": float(s.end_sec), "text": (s.text or "").strip()}
        for s in segments
        if (s.text or "").strip()
    ]
    segs.sort(key=lambda s: s["start"])
    if not segs:
        return []

    candidates: list[dict[str, Any]] = []
    n = len(segs)
    for i in range(n):
        start = segs[i]["start"]
        if start >= video_duration:
            break
        end = start
        texts: list[str] = []
        best: dict[str, Any] | None = None
        for j in range(i, n):
            seg = segs[j]
            if seg["start"] - start > max_dur:
                break
            end = seg["end"]
            texts.append(seg["text"])
            dur = end - start
            if dur > max_dur:
                break
            if dur < min_dur:
                continue
            text = " ".join(texts)
            score = _score_window_text(text, dur)
            # Bonus for starting right after a pause (natural sentence boundary).
            if i > 0:
                gap = segs[i]["start"] - segs[i - 1]["end"]
                if gap >= 0.8:
                    score += 5.0
            score = round(max(0.0, min(100.0, score)), 1)
            if best is None or score > best["score"]:
                best = {
                    "start_sec": round(start, 3),
                    "end_sec": round(min(end, video_duration), 3),
                    "title": _title_from_text(text),
                    "description": text[:2000],
                    "category": "local_transcript",
                    "rationale": "Seleção local: palavras-chave, perguntas, ênfase e ritmo de fala.",
                    "score": score,
                    "transcript_text": text[:4000],
                }
        if best is not None:
            candidates.append(best)

    return _dedupe(candidates)[:max_clips]


# ---------------------------------------------------------------------------
# Audio energy analysis (FFmpeg-based, works without speech)
# ---------------------------------------------------------------------------

def read_audio_pcm(video_path: str | Path, sample_rate: int = 8000) -> np.ndarray | None:
    """Decode the audio track to mono int16 PCM using FFmpeg."""
    path = Path(video_path)
    if not path.exists():
        return None

    with tempfile.NamedTemporaryFile(suffix=".raw", delete=False) as tmp:
        tmp_path = Path(tmp.name)

    try:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(path),
            "-vn", "-acodec", "pcm_s16le", "-ar", str(sample_rate), "-ac", "1",
            "-f", "s16le", str(tmp_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, timeout=1800)
        if proc.returncode != 0 or not tmp_path.exists() or tmp_path.stat().st_size == 0:
            logger.warning("Audio decode failed: %s", proc.stderr.decode("utf-8", "replace")[-300:])
            return None
        data = np.fromfile(tmp_path, dtype=np.int16)
        if data.size == 0:
            return None
        return data.astype(np.float32) / 32768.0
    except Exception as e:
        logger.warning("Audio decode error: %s", e)
        return None
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def suggest_clips_by_audio(
    video_path: str | Path,
    *,
    video_duration: float,
    max_clips: int = 5,
    min_dur: float = 15.0,
    max_dur: float = 60.0,
    sample_rate: int = 8000,
    chunk: float = 5.0,
) -> list[dict[str, Any]]:
    """Pick loud/energetic windows from the audio track."""
    samples = read_audio_pcm(video_path, sample_rate=sample_rate)
    if samples is None:
        return []

    chunk_samples = max(1, int(chunk * sample_rate))
    total_chunks = len(samples) // chunk_samples
    if total_chunks < 3:
        return []

    # Per-chunk RMS.
    trimmed = samples[: total_chunks * chunk_samples].reshape(total_chunks, chunk_samples)
    rms = np.sqrt(np.mean(trimmed ** 2, axis=1)).astype(np.float64)

    # Smooth over 3 chunks so a single spike doesn't win everything.
    kernel = np.ones(3) / 3.0
    smooth = np.convolve(rms, kernel, mode="same")

    if float(smooth.max()) <= 0:
        return []

    duration = min(max_dur, max(min_dur, 30.0))
    candidates: list[dict[str, Any]] = []
    for i in range(total_chunks):
        energy = float(smooth[i] / smooth.max())

        # Skip very quiet windows.
        if energy < 0.25:
            continue

        peak_time = (i + 0.5) * chunk
        start = max(0.0, peak_time - duration / 2.0)
        end = min(video_duration, start + duration)
        if end - start < min_dur:
            start = max(0.0, end - min_dur)
        if end - start < min(3.0, min_dur):
            continue

        score = 45.0 + energy * 50.0
        candidates.append({
            "start_sec": round(start, 3),
            "end_sec": round(end, 3),
            "title": f"Momento de maior energia (~{peak_time:.0f}s)",
            "description": "Trecho selecionado pela intensidade de áudio.",
            "category": "local_audio",
            "rationale": f"Energia relativa do áudio: {energy:.2f}.",
            "score": round(min(100.0, score), 1),
            "transcript_text": "",
        })

    deduped = _dedupe(candidates)
    deduped.sort(key=lambda c: c["score"], reverse=True)
    return deduped[:max_clips]


def suggest_clips_local(
    transcript: Any | None,
    video_path: str | Path,
    *,
    video_duration: float,
    max_clips: int = 5,
    min_dur: float = 15.0,
    max_dur: float = 60.0,
) -> list[dict[str, Any]]:
    """Best-effort offline selection: transcript first, audio energy as fallback."""
    if transcript is not None:
        try:
            clips = suggest_clips_by_transcript(
                list(transcript.segments),
                video_duration=video_duration,
                max_clips=max_clips,
                min_dur=min_dur,
                max_dur=max_dur,
            )
            if clips:
                return clips
        except Exception:
            logger.exception("Transcript-based local selection failed")

    return suggest_clips_by_audio(
        video_path,
        video_duration=video_duration,
        max_clips=max_clips,
        min_dur=min_dur,
        max_dur=max_dur,
    )

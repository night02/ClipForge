from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Callable

from app.core.cancellation import JobCanceled

# Patch av.open to ignore metadata_errors kwarg (incompatibility between av 19.0.2 and faster-whisper 1.1.0)
try:
    import av

    _original_av_open = av.open

    def _patched_av_open(*args, **kwargs):
        kwargs.pop("metadata_errors", None)
        return _original_av_open(*args, **kwargs)

    av.open = _patched_av_open
except Exception:
    pass

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.transcript import Transcript, TranscriptSegment
from app.models.video import VideoAsset


class TranscriptionError(RuntimeError):
    pass


def get_video_transcript(db: Session, video_id: int) -> Transcript | None:
    return db.query(Transcript).filter(Transcript.video_id == video_id).first()


def transcribe_video(
    db: Session,
    video: VideoAsset,
    *,
    language: str | None = None,
    model_size: str | None = None,
    progress_cb: Callable[[float], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> Transcript:
    existing = get_video_transcript(db, video.id)
    if existing and existing.segments:
        return existing

    media_path = Path(video.stored_path)
    if not media_path.exists():
        raise TranscriptionError(f"Arquivo de vídeo não encontrado: {media_path}")

    model_size = model_size or settings.whisper_model
    lang = None if not language or language == "auto" else language

    try:
        from faster_whisper import WhisperModel
    except Exception as e:
        raise TranscriptionError(f"faster-whisper indisponível: {e}") from e

    try:
        model = WhisperModel(model_size, device=settings.whisper_device, compute_type=settings.whisper_compute_type)
        try:
            segments_iter, info = model.transcribe(
                str(media_path),
                language=lang,
                vad_filter=True,
                word_timestamps=True,
                beam_size=1,
                condition_on_previous_text=False,
            )
        except Exception as vad_err:
            # Some packaged builds ship without the Silero VAD assets. Retry without VAD
            # instead of failing the whole transcription.
            msg = str(vad_err).lower()
            if "silero" in msg or "onnx" in msg or "vad" in msg or "no_suchfile" in msg:
                segments_iter, info = model.transcribe(
                    str(media_path),
                    language=lang,
                    vad_filter=False,
                    word_timestamps=True,
                    beam_size=1,
                    condition_on_previous_text=False,
                )
            else:
                raise
    except Exception as e:
        raise TranscriptionError(f"Falha na transcrição: {e}") from e

    # Clear old transcript if present
    if existing:
        db.delete(existing)
        db.commit()

    transcript = Transcript(
        video_id=video.id,
        language=getattr(info, "language", None) or lang or "unknown",
        model=model_size,
        text="",
    )
    db.add(transcript)
    db.flush()

    full_parts: list[str] = []
    total_dur = float(video.duration_sec or 0.0)
    for seg in segments_iter:
        if cancel_event is not None and cancel_event.is_set():
            raise JobCanceled("Transcrição cancelada pelo usuário.")
        text = (seg.text or "").strip()
        if not text:
            continue
        words = []
        for w in (getattr(seg, "words", None) or []):
            words.append({
                "start": float(getattr(w, "start", seg.start) or seg.start),
                "end": float(getattr(w, "end", seg.end) or seg.end),
                "word": str(getattr(w, "word", "")).strip(),
                "prob": float(getattr(w, "probability", 0.0) or 0.0),
            })
        db.add(TranscriptSegment(
            transcript_id=transcript.id,
            start_sec=float(seg.start),
            end_sec=float(seg.end),
            text=text,
            words_json=json.dumps(words, ensure_ascii=False),
        ))
        full_parts.append(text)

        if progress_cb is not None and total_dur > 0:
            try:
                progress_cb(min(1.0, float(seg.end) / total_dur))
            except Exception:
                pass

    transcript.text = "\n".join(full_parts)
    db.commit()
    db.refresh(transcript)
    return transcript


def apply_diarization(db: Session, transcript: Transcript, audio_path: str | None = None) -> Transcript:
    """Apply speaker diarization to a transcript's segments."""
    from app.services.diarization_service import diarize_segments, extract_audio_from_video
    from app.models.video import VideoAsset
    import tempfile
    from pathlib import Path

    video = db.get(VideoAsset, transcript.video_id)
    if not video:
        return transcript

    # Extract audio if not provided
    if audio_path is None:
        tmp_audio = Path(tempfile.gettempdir()) / f"audio_{transcript.video_id}.wav"
        try:
            audio_path = str(extract_audio_from_video(video.stored_path, tmp_audio))
        except Exception:
            audio_path = None

    # Build segment dicts
    seg_dicts = []
    for seg in transcript.segments:
        seg_dicts.append({
            "start": seg.start_sec,
            "end": seg.end_sec,
            "text": seg.text,
        })

    # Diarize
    try:
        diarized = diarize_segments(seg_dicts, audio_path=audio_path)
    except Exception:
        diarized = diarize_segments(seg_dicts, audio_path=None)

    # Update segments
    for seg, d in zip(transcript.segments, diarized):
        seg.speaker = d.get("speaker", seg.speaker)

    db.commit()
    db.refresh(transcript)
    return transcript


def transcript_to_prompt_payload(transcript: Transcript, max_segments: int = 2000) -> dict[str, Any]:
    segs = transcript.segments[:max_segments]
    return {
        "language": transcript.language,
        "segments": [
            {
                "start": round(s.start_sec, 2),
                "end": round(s.end_sec, 2),
                "text": s.text,
            }
            for s in segs
        ],
    }

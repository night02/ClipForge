from __future__ import annotations

import json
import threading
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import settings
from app.models.live_session import LiveSession
from app.services import live_capture_service
from app.services.live_analysis_service import analyze_audio_intensity, detect_moments, suggest_clips_from_moments

router = APIRouter()

# Track analysis threads
_analysis_threads: dict[int, threading.Thread] = {}
_analysis_lock = threading.Lock()


class LiveStartRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    source_url: str = Field(min_length=1)
    buffer_minutes: int = Field(default=10, ge=1, le=60)
    chunk_duration_sec: float = Field(default=30.0, ge=10, le=120)


class LiveSessionOut(BaseModel):
    id: int
    name: str
    source_url: str
    platform: str
    status: str
    output_dir: str | None
    recording_path: str | None
    duration_sec: float
    buffer_minutes: int
    chunk_duration_sec: float
    transcript_text: str | None
    moments: list | None
    suggested_clips: list | None
    error: str | None
    created_at: str
    started_at: str | None
    stopped_at: str | None

    class Config:
        from_attributes = True


def _to_out(s: LiveSession) -> dict:
    moments = None
    if s.moments_json:
        try:
            moments = json.loads(s.moments_json)
        except Exception:
            moments = None
    clips = None
    if s.clips_json:
        try:
            clips = json.loads(s.clips_json)
        except Exception:
            clips = None
    return {
        "id": s.id,
        "name": s.name,
        "source_url": s.source_url,
        "platform": s.platform,
        "status": s.status,
        "output_dir": s.output_dir,
        "recording_path": s.recording_path,
        "duration_sec": s.duration_sec,
        "buffer_minutes": s.buffer_minutes,
        "chunk_duration_sec": s.chunk_duration_sec,
        "transcript_text": s.transcript_text,
        "moments": moments,
        "suggested_clips": clips,
        "error": s.error,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "started_at": s.started_at.isoformat() if s.started_at else None,
        "stopped_at": s.stopped_at.isoformat() if s.stopped_at else None,
    }


def _run_analysis(session_id: int):
    """Background thread for live analysis."""
    from datetime import datetime, timezone

    db = None
    try:
        from app.db.session import SessionLocal
        db = SessionLocal()
        session = db.get(LiveSession, session_id)
        if not session:
            return

        output_dir = Path(session.output_dir) if session.output_dir else None
        if not output_dir:
            return

        chunk_duration = session.chunk_duration_sec
        all_moments = []
        all_clips = []

        while True:
            # Check if still recording
            db.refresh(session)
            if session.status not in ("recording",):
                break

            # Get latest segments
            segments = live_capture_service.list_segments(output_dir)
            if not segments:
                import time
                time.sleep(5)
                continue

            # Analyze the latest segment
            latest = segments[-1]
            try:
                # Extract audio and analyze intensity
                audio_tmp = output_dir / f"audio_{latest.stem}.wav"
                from app.services.live_analysis_service import extract_audio_chunk
                audio_path = extract_audio_chunk(
                    str(latest), str(audio_tmp),
                    start=0, duration=chunk_duration,
                )
                if audio_path:
                    intensity = analyze_audio_intensity(str(audio_path), chunk_duration=5.0)
                    moments = detect_moments(intensity, threshold_percentile=75)
                    # Adjust moment times to absolute
                    base_time = session.duration_sec
                    for m in moments:
                        m["time"] = round(base_time + m["time"], 2)
                        m["end"] = round(base_time + m["end"], 2)
                    all_moments.extend(moments)

                    clips = suggest_clips_from_moments(moments, max_clips=5)
                    for c in clips:
                        c["start_sec"] = round(base_time + c["start_sec"], 2)
                        c["end_sec"] = round(base_time + c["end_sec"], 2)
                    all_clips.extend(clips)

                    # Update session
                    session.moments_json = json.dumps(all_moments, ensure_ascii=False)
                    session.clips_json = json.dumps(all_clips, ensure_ascii=False)
                    session.duration_sec = base_time + chunk_duration
                    db.commit()

                    # Clean up temp audio
                    try:
                        audio_tmp.unlink(missing_ok=True)
                    except Exception:
                        pass
            except Exception as e:
                # Analysis failure should not stop recording
                session.error = f"Análise parcial falhou: {str(e)[:200]}"
                db.commit()

            # Maintain circular buffer
            max_segments = int(session.buffer_minutes * 60 / chunk_duration)
            live_capture_service.cleanup_old_segments(output_dir, max_segments)

            import time
            time.sleep(chunk_duration)

    except Exception as e:
        if db:
            try:
                session = db.get(LiveSession, session_id)
                if session:
                    session.status = "error"
                    session.error = str(e)[:500]
                    db.commit()
            except Exception:
                pass
    finally:
        if db:
            db.close()


@router.get("/live/platforms")
def get_live_platforms():
    return {
        "platforms": [
            {"id": "twitch", "name": "Twitch", "supports_capture": True},
            {"id": "youtube", "name": "YouTube", "supports_capture": True},
            {"id": "kick", "name": "Kick", "supports_capture": True},
            {"id": "generic", "name": "URL direta", "supports_capture": True},
        ]
    }


@router.get("/live/capture-stats")
def get_capture_stats():
    """Get resource usage stats for all active captures."""
    return live_capture_service.get_all_capture_stats()


@router.get("/live/active")
def get_active_sessions(db: Session = Depends(get_db)):
    """Get all currently recording sessions with their stats."""
    sessions = db.query(LiveSession).filter(LiveSession.status == "recording").all()
    result = []
    for s in sessions:
        stats = live_capture_service.get_capture_stats(s.id)
        result.append({
            **_to_out(s),
            "capture_stats": stats,
        })
    return result


@router.post("/live/start")
def start_live_session(payload: LiveStartRequest, db: Session = Depends(get_db)):
    # Validate URL
    from app.services.url_import_service import validate_url
    is_valid, msg, platform = validate_url(payload.source_url)
    if not is_valid:
        raise HTTPException(status_code=400, detail=msg)

    # Get stream info
    try:
        info = live_capture_service.get_stream_info(payload.source_url)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Não foi possível acessar o stream: {e}")

    if not info.get("is_live"):
        raise HTTPException(status_code=400, detail="A URL não parece ser uma transmissão ao vivo.")

    # Create session
    output_dir = settings.resolved_storage_dir / "live" / f"session_{int(__import__('time').time())}"
    session = LiveSession(
        name=payload.name,
        source_url=payload.source_url,
        platform=platform or "generic",
        status="recording",
        output_dir=str(output_dir),
        buffer_minutes=payload.buffer_minutes,
        chunk_duration_sec=payload.chunk_duration_sec,
        started_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    # Check concurrency limit
    if not live_capture_service.can_start_capture():
        active = live_capture_service.get_active_capture_count()
        raise HTTPException(
            status_code=429,
            detail=f"Limite de capturas simultâneas atingido ({active}/{live_capture_service.MAX_CONCURRENT_CAPTURES}). Pare uma captura antes de iniciar outra.",
        )

    # Start capture
    try:
        proc = live_capture_service.start_capture(
            session.id, payload.source_url, output_dir,
            segment_duration=int(payload.chunk_duration_sec),
        )
        session.pid = proc.pid
        db.commit()
    except Exception as e:
        session.status = "error"
        session.error = str(e)
        db.commit()
        raise HTTPException(status_code=500, detail=f"Falha ao iniciar captura: {e}")

    # Start analysis thread
    thread = threading.Thread(target=_run_analysis, args=(session.id,), daemon=True)
    with _analysis_lock:
        _analysis_threads[session.id] = thread
    thread.start()

    return _to_out(session)


@router.post("/live/{session_id}/stop")
def stop_live_session(session_id: int, db: Session = Depends(get_db)):
    session = db.get(LiveSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    session.status = "stopped"
    session.stopped_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)

    # Stop capture
    live_capture_service.stop_capture(session_id)

    # Check for capture errors
    stderr = live_capture_service.get_capture_stderr(session_id)
    if stderr:
        lines = [l for l in stderr.strip().splitlines() if l.strip()]
        if lines and "error" in stderr.lower():
            session.error = "Aviso: " + lines[-1]

    # Stop analysis thread
    with _analysis_lock:
        thread = _analysis_threads.pop(session_id, None)
    if thread and thread.is_alive():
        thread.join(timeout=5)

    # Merge segments into final recording
    if session.output_dir:
        output_dir = Path(session.output_dir)
        recording_path = output_dir / "recording.mp4"
        try:
            result = live_capture_service.merge_segments(output_dir, recording_path)
            if result:
                session.recording_path = str(result)
        except Exception as e:
            session.error = f"Gravação salva, mas merge falhou: {e}"

    # Calculate duration
    if session.started_at and session.stopped_at:
        session.duration_sec = (session.stopped_at - session.started_at).total_seconds()

    db.commit()
    db.refresh(session)
    return _to_out(session)


@router.get("/live/sessions")
def list_live_sessions(db: Session = Depends(get_db)):
    sessions = db.query(LiveSession).order_by(LiveSession.created_at.desc()).all()
    return [_to_out(s) for s in sessions]


@router.get("/live/{session_id}")
def get_live_session(session_id: int, db: Session = Depends(get_db)):
    session = db.get(LiveSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")
    # Update status if capture died
    if session.status == "recording" and not live_capture_service.is_capturing(session_id):
        session.status = "error"
        stderr = live_capture_service.get_capture_stderr(session_id)
        if stderr:
            # Get last few lines of stderr
            lines = [l for l in stderr.strip().splitlines() if l.strip()]
            session.error = "Captura interrompida: " + (lines[-1] if lines else "erro desconhecido")
        else:
            session.error = "Captura interrompida inesperadamente (sem detalhes de erro)"
        db.commit()
    return _to_out(session)


@router.delete("/live/{session_id}")
def delete_live_session(session_id: int, db: Session = Depends(get_db)):
    session = db.get(LiveSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")
    if session.status == "recording":
        live_capture_service.stop_capture(session_id)
    db.delete(session)
    db.commit()
    return {"removed": True}


@router.get("/live/{session_id}/segments")
def list_live_segments(session_id: int, db: Session = Depends(get_db)):
    session = db.get(LiveSession, session_id)
    if not session or not session.output_dir:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")
    segments = live_capture_service.list_segments(Path(session.output_dir))
    return {"segments": [s.name for s in segments], "count": len(segments)}


@router.post("/live/{session_id}/export-clip")
def export_live_clip(session_id: int, payload: dict, db: Session = Depends(get_db)):
    """Export a clip from a live session recording."""
    session = db.get(LiveSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")
    if not session.recording_path:
        raise HTTPException(status_code=400, detail="Gravação não disponível. Pare a sessão primeiro.")

    recording = Path(session.recording_path)
    if not recording.exists():
        raise HTTPException(status_code=404, detail="Arquivo de gravação não encontrado")

    start = float(payload.get("start_sec", 0))
    end = float(payload.get("end_sec", 0))
    if end <= start:
        raise HTTPException(status_code=400, detail="end_sec deve ser maior que start_sec")

    out_dir = settings.resolved_storage_dir / "clips"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"live_clip_{session_id}_{int(start)}_{int(end)}.mp4"

    import subprocess
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(start),
        "-to", str(end),
        "-i", str(recording),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        str(out_path),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if p.returncode != 0:
        raise HTTPException(status_code=500, detail=f"Falha ao exportar: {p.stderr[-200:]}")

    return {"path": str(out_path), "start_sec": start, "end_sec": end, "duration": round(end - start, 2)}

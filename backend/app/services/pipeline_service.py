from __future__ import annotations

import logging
from sqlalchemy.orm import Session

from app.core.cancellation import JobCanceled, get as get_cancel_event, is_requested
from app.models.clip import Clip
from app.models.job import Job
from app.models.project import Project
from app.models.video import VideoAsset
from app.services import clip_service, job_service
from app.services.ai_service import AIServiceError, suggest_clips
from app.services.local_selection_service import suggest_clips_local
from app.services.settings_service import get_ai_config
from app.services.transcription_service import TranscriptionError, transcribe_video, transcript_to_prompt_payload

logger = logging.getLogger("clipforge.pipeline")


class PipelineError(RuntimeError):
    pass


def _check_cancel(job_id: int) -> None:
    if is_requested(job_id):
        raise JobCanceled("Job cancelado pelo usuário.")


def run_generate_clips(db: Session, job_id: int) -> None:
    job = db.get(Job, job_id)
    if not job:
        return
    try:
        job_service.mark_running(db, job_id, stage="loading", message="Carregando projeto e vídeo")
        _check_cancel(job_id)
        project = db.get(Project, job.project_id) if job.project_id else None
        video = db.get(VideoAsset, job.video_id) if job.video_id else None
        if not project or not video:
            raise PipelineError("Projeto ou vídeo não encontrado para o job.")

        payload = {}
        if job.payload_json:
            import json
            try:
                payload = json.loads(job.payload_json)
            except Exception:
                payload = {}

        max_clips = int(payload.get("max_clips", 5))
        min_dur = float(payload.get("min_duration_sec", 15))
        max_dur = float(payload.get("max_duration_sec", 60))
        aspect = payload.get("aspect") or project.target_aspect or "9:16"

        job_service.update_job(db, job_id, stage="transcribing", message="Transcrevendo áudio/vídeo", progress=0.1)

        import time as _time

        _last = {"t": 0.0}

        def _progress(fraction: float) -> None:
            now = _time.monotonic()
            if now - _last["t"] < 5.0:
                return
            _last["t"] = now
            pct = min(99, int(fraction * 100))
            job_service.update_job(
                db, job_id, stage="transcribing",
                message=f"Transcrevendo áudio/vídeo ({pct}%)",
                progress=0.1 + 0.35 * max(0.0, min(1.0, fraction)),
            )

        transcript = transcribe_video(
            db, video,
            language=project.language,
            progress_cb=_progress,
            cancel_event=get_cancel_event(job_id),
        )
        _check_cancel(job_id)

        job_service.update_job(db, job_id, stage="analyzing", message="Analisando momentos do vídeo", progress=0.45)
        ai_cfg = get_ai_config(db)
        ai_ready = bool(ai_cfg.model) and bool(
            ai_cfg.base_url or ai_cfg.provider in {"openai", "groq", "openrouter", "ollama", "opencode-zen", "gemini"}
        )

        suggestions = []
        selection_mode = "local"
        if ai_ready:
            try:
                job_service.update_job(db, job_id, stage="analyzing", message="Analisando momentos com IA", progress=0.45)
                suggestions = suggest_clips(
                    ai_cfg,
                    transcript_payload=transcript_to_prompt_payload(transcript),
                    video_duration=float(video.duration_sec or 0.0),
                    max_clips=max_clips,
                    min_dur=min_dur,
                    max_dur=max_dur,
                )
                selection_mode = "ai"
            except AIServiceError as e:
                logger.warning("AI selection failed, falling back to local analysis: %s", e)
                job_service.update_job(
                    db, job_id, stage="analyzing",
                    message="IA falhou; usando análise local (transcrição + energia de áudio)",
                    progress=0.5,
                )

        if not suggestions:
            job_service.update_job(
                db, job_id, stage="analyzing",
                message="IA não configurada; selecionando cortes localmente (transcrição + energia de áudio)",
                progress=0.5,
            )
            suggestions = suggest_clips_local(
                transcript,
                video.stored_path,
                video_duration=float(video.duration_sec or 0.0),
                max_clips=max_clips,
                min_dur=min_dur,
                max_dur=max_dur,
            )
            selection_mode = "local"

        if not suggestions:
            raise PipelineError(
                "Não foi possível selecionar cortes automaticamente. "
                "Verifique se o vídeo tem áudio e tente novamente, ou configure uma IA em Configurações > IA."
            )

        _check_cancel(job_id)
        job_service.update_job(db, job_id, stage="creating_clips", message="Criando cortes sugeridos", progress=0.7)
        clips = clip_service.create_clips_from_suggestions(db, project_id=project.id, video_id=video.id, suggestions=suggestions, aspect=aspect)
        _check_cancel(job_id)

        # MVP: render first clip automatically to prove real pipeline; others remain suggested for manual render.
        rendered = []
        if clips:
            job_service.update_job(db, job_id, stage="rendering", message="Renderizando primeiro corte (MVP)", progress=0.85)
            try:
                c = clip_service.render_clip(db, clips[0], aspect=aspect, job_id=job_id)
                rendered.append(c.id)
            except JobCanceled:
                raise
            except Exception as e:
                logger.exception("Render failed")
                # keep suggestions but mark job partial failure? better complete with warning
                job_service.update_job(db, job_id, message=f"Cortes sugeridos criados, mas render falhou: {e}")

        _check_cancel(job_id)
        mode_label = "IA" if selection_mode == "ai" else "análise local"
        job_service.mark_completed(
            db,
            job_id,
            message=f"{len(clips)} cortes sugeridos ({mode_label}); {len(rendered)} renderizados.",
            result={"clip_ids": [c.id for c in clips], "rendered_clip_ids": rendered, "selection_mode": selection_mode},
        )
    except JobCanceled:
        logger.info("Pipeline job %s canceled", job_id)
        job_service.mark_canceled(db, job_id, message="Cancelado pelo usuário")
    except (PipelineError, TranscriptionError, AIServiceError) as e:
        logger.warning("Pipeline job %s failed: %s", job_id, e)
        job_service.mark_failed(db, job_id, str(e))
    except Exception as e:
        logger.exception("Pipeline job %s crashed", job_id)
        job_service.mark_failed(db, job_id, f"Erro interno: {e}")

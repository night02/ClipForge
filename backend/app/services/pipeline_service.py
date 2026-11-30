from __future__ import annotations

import logging
from sqlalchemy.orm import Session

from app.models.clip import Clip
from app.models.job import Job
from app.models.project import Project
from app.models.video import VideoAsset
from app.services import clip_service, job_service
from app.services.ai_service import AIServiceError, suggest_clips
from app.services.settings_service import get_ai_config
from app.services.transcription_service import TranscriptionError, transcribe_video, transcript_to_prompt_payload

logger = logging.getLogger("clipforge.pipeline")


class PipelineError(RuntimeError):
    pass


def run_generate_clips(db: Session, job_id: int) -> None:
    job = db.get(Job, job_id)
    if not job:
        return
    try:
        job_service.mark_running(db, job_id, stage="loading", message="Carregando projeto e vídeo")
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
        transcript = transcribe_video(db, video, language=project.language)

        job_service.update_job(db, job_id, stage="analyzing", message="Analisando momentos com IA", progress=0.45)
        ai_cfg = get_ai_config(db)
        if not ai_cfg.model or not (ai_cfg.base_url or ai_cfg.provider in {"openai","groq","openrouter","ollama"}):
            # Graceful failure: no AI configured
            raise PipelineError("Provedor/modelo de IA não configurado. Configure em Configurações > IA.")

        suggestions = suggest_clips(
            ai_cfg,
            transcript_payload=transcript_to_prompt_payload(transcript),
            video_duration=float(video.duration_sec or 0.0),
            max_clips=max_clips,
            min_dur=min_dur,
            max_dur=max_dur,
        )
        if not suggestions:
            raise PipelineError("A IA não retornou cortes válidos para este vídeo.")

        job_service.update_job(db, job_id, stage="creating_clips", message="Criando cortes sugeridos", progress=0.7)
        clips = clip_service.create_clips_from_suggestions(db, project_id=project.id, video_id=video.id, suggestions=suggestions, aspect=aspect)

        # MVP: render first clip automatically to prove real pipeline; others remain suggested for manual render.
        rendered = []
        if clips:
            job_service.update_job(db, job_id, stage="rendering", message="Renderizando primeiro corte (MVP)", progress=0.85)
            try:
                c = clip_service.render_clip(db, clips[0], aspect=aspect)
                rendered.append(c.id)
            except Exception as e:
                logger.exception("Render failed")
                # keep suggestions but mark job partial failure? better complete with warning
                job_service.update_job(db, job_id, message=f"Cortes sugeridos criados, mas render falhou: {e}")

        job_service.mark_completed(db, job_id, message=f"{len(clips)} cortes sugeridos; {len(rendered)} renderizados.", result={"clip_ids": [c.id for c in clips], "rendered_clip_ids": rendered})
    except (PipelineError, TranscriptionError, AIServiceError) as e:
        logger.warning("Pipeline job %s failed: %s", job_id, e)
        job_service.mark_failed(db, job_id, str(e))
    except Exception as e:
        logger.exception("Pipeline job %s crashed", job_id)
        job_service.mark_failed(db, job_id, f"Erro interno: {e}")

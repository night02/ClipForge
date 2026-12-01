from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings
from app.models.clip import Clip
from app.models.publish_job import PublishJob
from app.models.social_account import SocialAccount
from app.services import social_service


def _clip_path(clip: Clip) -> Path | None:
    if not clip.output_path:
        return None
    p = Path(clip.output_path)
    return p if p.exists() else None


def _refresh_if_needed(db, account: SocialAccount) -> SocialAccount:
    # Best-effort token refresh using stored refresh_token
    try:
        tokens = social_service.refresh_access_token(account.platform, account.refresh_token or "")
        if tokens and tokens.access_token:
            account.access_token = tokens.access_token
            if tokens.refresh_token:
                account.refresh_token = tokens.refresh_token
            if tokens.expires_at:
                account.token_expires_at = tokens.expires_at
            db.commit()
            db.refresh(account)
    except Exception:
        pass
    return account


def queue_publish(db, clip_id: int, account_id: int, scheduled_at: datetime | None = None) -> PublishJob:
    clip = db.get(Clip, clip_id)
    if not clip:
        raise ValueError("Clip não encontrado")
    account = db.get(SocialAccount, account_id)
    if not account:
        raise ValueError("Conta não encontrada")
    if scheduled_at is not None and scheduled_at.tzinfo is not None:
        scheduled_at = scheduled_at.replace(tzinfo=None)
    job = PublishJob(
        clip_id=clip_id,
        account_id=account_id,
        platform=account.platform,
        status="queued",
        scheduled_at=scheduled_at,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _publish_youtube(account: SocialAccount, clip: Clip) -> str:
    path = _clip_path(clip)
    if not path:
        raise RuntimeError("Clip não renderizado. Renderize antes de publicar.")
    access_token = account.access_token or ""
    if not access_token:
        raise RuntimeError("Token de acesso ausente para a conta.")

    title = clip.title or f"ClipForge clip #{clip.id}"
    description = clip.description or clip.rationale or ""
    metadata = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": ["ClipForge"],
            "categoryId": "22",
        },
        "status": {"privacyStatus": "unlisted"},
    }

    # Resumable upload session
    init_url = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Length": str(path.stat().st_size),
        "X-Upload-Content-Type": "video/mp4",
    }
    with httpx.Client(timeout=60) as client:
        r = client.post(init_url, headers=headers, content=json.dumps(metadata))
        if r.status_code not in (200, 201):
            raise RuntimeError(f"Falha ao iniciar upload YouTube: {r.status_code} {r.text[:300]}")
        upload_url = r.headers.get("Location")
        if not upload_url:
            raise RuntimeError("YouTube não retornou URL de upload.")

        with path.open("rb") as f:
            data = f.read()
        up = client.put(
            upload_url,
            headers={"Content-Type": "video/mp4", "Content-Length": str(len(data))},
            content=data,
            timeout=300,
        )
        if up.status_code not in (200, 201):
            raise RuntimeError(f"Falha no upload YouTube: {up.status_code} {up.text[:300]}")
        vid = up.json().get("id")
        if not vid:
            raise RuntimeError("YouTube não retornou id do vídeo.")
        return f"https://youtu.be/{vid}"


def process_publish(db, job_id: int) -> PublishJob:
    job = db.get(PublishJob, job_id)
    if not job:
        raise ValueError("Job não encontrado")
    if job.status in ("published", "canceled"):
        return job
    job.status = "running"
    job.error = None
    db.commit()
    db.refresh(job)

    clip = db.get(Clip, job.clip_id)
    account = db.get(SocialAccount, job.account_id)
    if not clip or not account:
        job.status = "failed"
        job.error = "Clip ou conta não encontrada"
        db.commit()
        return job

    account = _refresh_if_needed(db, account)

    try:
        if job.platform == "youtube":
            url = _publish_youtube(account, clip)
        else:
            raise RuntimeError(f"Publicação automática não implementada para {job.platform}.")
        job.status = "published"
        job.published_url = url
        job.error = None
    except Exception as e:
        job.status = "failed"
        job.error = str(e)[:1000]
    db.commit()
    db.refresh(job)
    return job


def list_publish_jobs(db, limit: int = 50) -> list[PublishJob]:
    return db.query(PublishJob).order_by(PublishJob.created_at.desc()).limit(limit).all()


def cancel_publish_job(db, job_id: int) -> PublishJob:
    job = db.get(PublishJob, job_id)
    if not job:
        raise ValueError("Job não encontrado")
    if job.status in ("published",):
        raise ValueError("Job já publicado")
    job.status = "canceled"
    db.commit()
    db.refresh(job)
    return job


def retry_publish_job(db, job_id: int) -> PublishJob:
    job = db.get(PublishJob, job_id)
    if not job:
        raise ValueError("Job não encontrado")
    job.status = "queued"
    job.error = None
    job.published_url = None
    db.commit()
    db.refresh(job)
    return job

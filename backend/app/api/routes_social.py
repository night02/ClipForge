from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.social_account import SocialAccount

router = APIRouter()

PLATFORMS = {
    "youtube": {
        "name": "YouTube",
        "auth_type": "oauth2",
        "scopes": ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"],
        "docs": "https://developers.google.com/youtube/v3/guides/auth/server-side-web-apps",
        "requires": ["client_id", "client_secret", "redirect_uri"],
    },
    "tiktok": {
        "name": "TikTok",
        "auth_type": "oauth2",
        "scopes": ["video.upload", "video.publish"],
        "docs": "https://developers.tiktok.com/doc/login-kit-web",
        "requires": ["client_key", "client_secret", "redirect_uri"],
    },
    "instagram": {
        "name": "Instagram",
        "auth_type": "oauth2",
        "scopes": ["instagram_basic", "instagram_content_publish"],
        "docs": "https://developers.facebook.com/docs/instagram-api/getting-started",
        "requires": ["app_id", "app_secret", "redirect_uri"],
    },
    "twitter": {
        "name": "X (Twitter)",
        "auth_type": "oauth2",
        "scopes": ["tweet.read", "tweet.write", "users.read"],
        "docs": "https://developer.twitter.com/en/docs/authentication/oauth-2-0",
        "requires": ["client_id", "client_secret", "redirect_uri"],
    },
}


class SocialAccountCreate(BaseModel):
    platform: str = Field(min_length=1)
    account_name: str = Field(min_length=1, max_length=200)
    account_id: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    scopes: str | None = None


class SocialAccountOut(BaseModel):
    id: int
    platform: str
    account_name: str
    account_id: str | None
    status: str
    scopes: str | None
    has_access_token: bool
    created_at: datetime
    updated_at: datetime
    last_error: str | None

    class Config:
        from_attributes = True


def _to_out(acc: SocialAccount) -> dict[str, Any]:
    return {
        "id": acc.id,
        "platform": acc.platform,
        "account_name": acc.account_name,
        "account_id": acc.account_id,
        "status": acc.status,
        "scopes": acc.scopes,
        "has_access_token": bool(acc.access_token),
        "created_at": acc.created_at,
        "updated_at": acc.updated_at,
        "last_error": acc.last_error,
    }


@router.get("/social/platforms")
def list_platforms():
    return {"platforms": [{"id": k, **v} for k, v in PLATFORMS.items()]}


@router.get("/social/accounts", response_model=list[SocialAccountOut])
def list_accounts(platform: str | None = None, db: Session = Depends(get_db)):
    q = db.query(SocialAccount)
    if platform:
        q = q.filter(SocialAccount.platform == platform)
    rows = q.order_by(SocialAccount.created_at.desc()).all()
    return [_to_out(r) for r in rows]


@router.post("/social/accounts", response_model=SocialAccountOut)
def create_account(payload: SocialAccountCreate, db: Session = Depends(get_db)):
    if payload.platform not in PLATFORMS:
        raise HTTPException(status_code=400, detail=f"Plataforma não suportada: {payload.platform}")
    acc = SocialAccount(
        platform=payload.platform,
        account_name=payload.account_name,
        account_id=payload.account_id,
        access_token=payload.access_token,
        refresh_token=payload.refresh_token,
        scopes=payload.scopes,
        status="connected" if payload.access_token else "disconnected",
    )
    db.add(acc)
    db.commit()
    db.refresh(acc)
    return _to_out(acc)


@router.delete("/social/accounts/{account_id}")
def delete_account(account_id: int, db: Session = Depends(get_db)):
    acc = db.get(SocialAccount, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Conta não encontrada")
    db.delete(acc)
    db.commit()
    return {"removed": True}


@router.post("/social/accounts/{account_id}/test")
def test_account(account_id: int, db: Session = Depends(get_db)):
    acc = db.get(SocialAccount, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Conta não encontrada")
    if not acc.access_token:
        acc.status = "disconnected"
        acc.last_error = "Token de acesso não configurado"
        db.commit()
        return {"ok": False, "detail": acc.last_error}
    # Real validation would call platform API; here we just check token presence
    acc.status = "connected"
    acc.last_error = None
    acc.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "detail": "Token presente. Validação completa requer integração com API da plataforma."}


@router.get("/social/accounts/{account_id}/oauth-url")
def get_oauth_url(account_id: int, db: Session = Depends(get_db)):
    """Return OAuth authorization URL template for a platform (requires app credentials)."""
    acc = db.get(SocialAccount, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Conta não encontrada")
    platform = PLATFORMS.get(acc.platform, {})
    return {
        "platform": acc.platform,
        "auth_type": platform.get("auth_type"),
        "scopes": platform.get("scopes", []),
        "docs": platform.get("docs"),
        "requires": platform.get("requires", []),
        "note": "OAuth completo requer registro de app na plataforma e configuração de client_id/secret. "
                "Use o fluxo manual (colar token) enquanto a integração OAuth automática não estiver configurada.",
    }

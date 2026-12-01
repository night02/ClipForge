from __future__ import annotations

from datetime import datetime, timedelta, timezone
from html import escape
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.secure_store import decrypt, encrypt
from app.models.social_account import SocialAccount
from app.services import social_service
from app.services.social_service import SocialAuthError

router = APIRouter()

PLATFORMS = {
    "youtube": {
        "name": "YouTube",
        "auth_type": "oauth2",
        "scopes": social_service.OAUTH["youtube"]["scopes"],
        "docs": "https://developers.google.com/youtube/v3/guides/auth/server-side-web-apps",
        "requires": ["client_id", "client_secret", "redirect_uri"],
    },
    "tiktok": {
        "name": "TikTok",
        "auth_type": "oauth2",
        "scopes": social_service.OAUTH["tiktok"]["scopes"],
        "docs": "https://developers.tiktok.com/doc/login-kit-web",
        "requires": ["client_key", "client_secret", "redirect_uri"],
    },
    "instagram": {
        "name": "Instagram",
        "auth_type": "oauth2",
        "scopes": social_service.OAUTH["instagram"]["scopes"],
        "docs": "https://developers.facebook.com/docs/instagram-api/getting-started",
        "requires": ["app_id", "app_secret", "redirect_uri"],
    },
    "twitter": {
        "name": "X (Twitter)",
        "auth_type": "oauth2",
        "scopes": social_service.OAUTH["twitter"]["scopes"],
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


class OAuthConfigIn(BaseModel):
    client_id: str = ""
    client_secret: str = ""
    redirect_uri: str = ""


class SocialAccountOut(BaseModel):
    id: int
    platform: str
    account_name: str
    account_id: str | None
    status: str
    scopes: str | None
    has_access_token: bool
    has_refresh_token: bool
    token_expires_at: datetime | None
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
        "has_refresh_token": bool(acc.refresh_token),
        "token_expires_at": acc.token_expires_at,
        "created_at": acc.created_at,
        "updated_at": acc.updated_at,
        "last_error": acc.last_error,
    }


def _apply_profile(acc: SocialAccount, profile: social_service.Profile) -> None:
    if profile.account_id:
        acc.account_id = profile.account_id
    if profile.account_name:
        acc.account_name = profile.account_name[:200]


def _store_tokens(acc: SocialAccount, tokens: social_service.TokenSet) -> None:
    acc.access_token = encrypt(tokens.access_token)
    if tokens.refresh_token:
        acc.refresh_token = encrypt(tokens.refresh_token)
    if tokens.expires_in:
        acc.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=tokens.expires_in)
    if tokens.scope:
        acc.scopes = tokens.scope[:2000]


def _verify_and_update(db: Session, acc: SocialAccount) -> dict[str, Any]:
    """Perform a real API call; never claim success without one."""
    token = decrypt(acc.access_token)
    if not token:
        acc.status = "disconnected"
        acc.last_error = "Token de acesso não configurado"
        db.commit()
        return {"ok": False, "detail": acc.last_error, "status": acc.status}
    try:
        profile = social_service.verify_token(acc.platform, token)
    except SocialAuthError as e:
        # Token expired and we have a refresh token: try to renew once.
        refresh = decrypt(acc.refresh_token)
        if not refresh:
            acc.status = "error"
            acc.last_error = str(e)
            db.commit()
            return {"ok": False, "detail": acc.last_error, "status": acc.status}
        try:
            tokens = social_service.refresh_access_token(
                acc.platform, refresh, social_service.get_oauth_config(db, acc.platform)
            )
            _store_tokens(acc, tokens)
            db.commit()
            profile = social_service.verify_token(acc.platform, tokens.access_token)
        except SocialAuthError as refresh_err:
            acc.status = "expired"
            acc.last_error = f"{e} Renovação automática falhou: {refresh_err}"
            db.commit()
            return {"ok": False, "detail": acc.last_error, "status": acc.status}
    _apply_profile(acc, profile)
    acc.status = "connected"
    acc.last_error = None
    acc.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "ok": True,
        "detail": f"Conectado como {profile.account_name or profile.account_id or 'conta verificada'}.",
        "status": acc.status,
        "account_name": acc.account_name,
        "account_id": acc.account_id,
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
        access_token=encrypt((payload.access_token or "").strip()),
        refresh_token=encrypt((payload.refresh_token or "").strip()),
        scopes=payload.scopes,
        status="unverified" if payload.access_token else "disconnected",
    )
    db.add(acc)
    db.commit()
    db.refresh(acc)
    if payload.access_token:
        _verify_and_update(db, acc)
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
    return _verify_and_update(db, acc)


@router.post("/social/accounts/{account_id}/refresh")
def refresh_account(account_id: int, db: Session = Depends(get_db)):
    acc = db.get(SocialAccount, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Conta não encontrada")
    token = decrypt(acc.refresh_token)
    if not token:
        raise HTTPException(status_code=400, detail="Esta conta não possui refresh token (use o OAuth).")
    try:
        tokens = social_service.refresh_access_token(
            acc.platform, token, social_service.get_oauth_config(db, acc.platform)
        )
    except SocialAuthError as e:
        acc.status = "expired"
        acc.last_error = str(e)
        db.commit()
        raise HTTPException(status_code=400, detail=str(e)) from e
    _store_tokens(acc, tokens)
    acc.status = "connected"
    acc.last_error = None
    db.commit()
    return {"ok": True, "detail": "Token renovado.", **_to_out(acc)}


# --- OAuth -----------------------------------------------------------------

@router.get("/social/oauth/{platform}/config")
def get_oauth_config(platform: str, db: Session = Depends(get_db)):
    if platform not in PLATFORMS:
        raise HTTPException(status_code=400, detail="Plataforma não suportada")
    return social_service.public_oauth_config(db, platform)


@router.put("/social/oauth/{platform}/config")
def put_oauth_config(platform: str, payload: OAuthConfigIn, db: Session = Depends(get_db)):
    if platform not in PLATFORMS:
        raise HTTPException(status_code=400, detail="Plataforma não suportada")
    try:
        return social_service.save_oauth_config(db, platform, payload.model_dump())
    except SocialAuthError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/social/oauth/{platform}/url")
def get_oauth_url(platform: str, db: Session = Depends(get_db)):
    if platform not in PLATFORMS:
        raise HTTPException(status_code=400, detail="Plataforma não suportada")
    cfg = social_service.get_oauth_config(db, platform)
    state, verifier = social_service.new_authorization_state(platform)
    try:
        url = social_service.build_authorize_url(
            platform, cfg.get("client_id", ""), cfg.get("redirect_uri") or social_service.default_redirect_uri(), state, verifier
        )
    except SocialAuthError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"url": url, "state": state, "redirect_uri": cfg.get("redirect_uri")}


@router.get("/social/oauth/callback", response_class=HTMLResponse)
def oauth_callback(code: str | None = None, state: str | None = None, error: str | None = None, db: Session = Depends(get_db)):
    """Finish the OAuth flow and store a verified account."""
    def page(ok: bool, message: str) -> HTMLResponse:
        color = "#34d399" if ok else "#f87171"
        return HTMLResponse(f"""<!doctype html><html><head><meta charset="utf-8">
<title>ClipForge — Conexão</title></head>
<body style="background:#0b0f1a;color:#e5e7eb;font-family:system-ui;display:flex;
align-items:center;justify-content:center;height:100vh;margin:0">
<div style="max-width:520px;padding:32px;border:1px solid #2b3346;border-radius:16px;background:#111827">
<h1 style="color:{color};font-size:20px">{'Conexão concluída' if ok else 'Falha na conexão'}</h1>
<p style="line-height:1.6">{escape(message)}</p>
<p style="color:#9ca3af;font-size:13px">Você pode fechar esta janela e voltar ao ClipForge.</p>
</div></body></html>""")

    if error:
        return page(False, f"A plataforma retornou um erro: {error}")
    if not code or not state:
        return page(False, "Parâmetros de autorização ausentes.")
    try:
        platform, verifier = social_service.consume_state(state)
        cfg = social_service.get_oauth_config(db, platform)
        tokens = social_service.exchange_code(
            platform, code, cfg, cfg.get("redirect_uri") or social_service.default_redirect_uri(), verifier
        )
        profile = social_service.verify_token(platform, tokens.access_token)
        acc = SocialAccount(
            platform=platform,
            account_name=profile.account_name or profile.account_id or "Conta conectada",
            account_id=profile.account_id,
            scopes=tokens.scope or " ".join(PLATFORMS[platform]["scopes"]),
            status="connected",
        )
        _store_tokens(acc, tokens)
        db.add(acc)
        db.commit()
        return page(True, f"{PLATFORMS[platform]['name']} conectado como {acc.account_name}. A conta já está disponível no app.")
    except SocialAuthError as e:
        return page(False, str(e))
    except Exception as e:
        return page(False, f"Erro inesperado: {e}")


@router.get("/social/accounts/{account_id}/oauth-url")
def get_legacy_oauth_url(account_id: int, db: Session = Depends(get_db)):
    """Deprecated: kept for older clients; use /social/oauth/{platform}/url."""
    acc = db.get(SocialAccount, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Conta não encontrada")
    return {
        "platform": acc.platform,
        "auth_type": "oauth2",
        "scopes": PLATFORMS.get(acc.platform, {}).get("scopes", []),
        "docs": PLATFORMS.get(acc.platform, {}).get("docs"),
        "requires": PLATFORMS.get(acc.platform, {}).get("requires", []),
        "note": "Use GET /api/social/oauth/{plataforma}/url para iniciar o fluxo real.",
    }

"""Real OAuth/token validation for social platforms.

No simulated publishing or fake "connected" states: every verification performs
an HTTP call to the platform and reports the actual result.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.secure_store import decrypt, encrypt
from app.models.setting import Setting

CALLBACK_PATH = "/api/social/oauth/callback"
TIMEOUT = 15.0


class SocialAuthError(RuntimeError):
    pass


@dataclass
class Profile:
    account_id: str | None = None
    account_name: str | None = None


@dataclass
class TokenSet:
    access_token: str
    refresh_token: str | None = None
    expires_in: int | None = None
    scope: str | None = None


OAUTH: dict[str, dict[str, Any]] = {
    "youtube": {
        "label": "YouTube",
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
        "scopes": [
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube.readonly",
        ],
        "pkce": True,
        "extra_auth": {"access_type": "offline", "prompt": "consent"},
        "client_id_key": "client_id",
        "client_secret_key": "client_secret",
    },
    "tiktok": {
        "label": "TikTok",
        "authorize": "https://www.tiktok.com/v2/auth/authorize/",
        "token": "https://open.tiktokapis.com/v2/oauth/token/",
        "scopes": ["user.info.basic", "video.publish"],
        "pkce": True,
        "client_id_key": "client_key",
        "client_secret_key": "client_secret",
    },
    "instagram": {
        "label": "Instagram",
        "authorize": "https://www.facebook.com/v20.0/dialog/oauth",
        "token": "https://graph.facebook.com/v20.0/oauth/access_token",
        "scopes": ["instagram_basic", "instagram_content_publish", "pages_manage_posts"],
        "pkce": False,
        "client_id_key": "client_id",
        "client_secret_key": "client_secret",
    },
    "twitter": {
        "label": "X (Twitter)",
        "authorize": "https://twitter.com/i/oauth2/authorize",
        "token": "https://api.twitter.com/2/oauth2/token",
        "scopes": ["tweet.read", "tweet.write", "users.read", "offline.access"],
        "pkce": True,
        "client_id_key": "client_id",
        "client_secret_key": "client_secret",
    },
}


def default_redirect_uri() -> str:
    return f"http://127.0.0.1:{settings.port}{CALLBACK_PATH}"


def _key(platform: str) -> str:
    return f"social.oauth.{platform}"


def get_oauth_config(db: Session, platform: str) -> dict[str, str]:
    row = db.get(Setting, _key(platform))
    base = {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": default_redirect_uri(),
    }
    if not row:
        return base
    try:
        data = json.loads(row.value_json)
        base.update({k: str(v) for k, v in data.items() if isinstance(v, str)})
        base["client_secret"] = decrypt(base.get("client_secret", ""))
    except Exception:
        pass
    return base


def save_oauth_config(db: Session, platform: str, cfg: dict[str, str]) -> dict[str, Any]:
    if platform not in OAUTH:
        raise SocialAuthError(f"Plataforma não suportada: {platform}")
    merged = get_oauth_config(db, platform)
    for k in ("client_id", "client_secret", "redirect_uri"):
        if k in cfg:
            merged[k] = str(cfg[k] or "").strip()
    stored = dict(merged)
    stored["client_secret"] = encrypt(stored.get("client_secret", ""))
    row = db.get(Setting, _key(platform))
    if row is None:
        row = Setting(key=_key(platform), value_json=json.dumps(stored))
        db.add(row)
    else:
        row.value_json = json.dumps(stored)
    db.commit()
    return public_oauth_config(db, platform)


def public_oauth_config(db: Session, platform: str) -> dict[str, Any]:
    cfg = get_oauth_config(db, platform)
    return {
        "platform": platform,
        "client_id": cfg.get("client_id", ""),
        "redirect_uri": cfg.get("redirect_uri") or default_redirect_uri(),
        "has_client_secret": bool(cfg.get("client_secret")),
        "scopes": OAUTH.get(platform, {}).get("scopes", []),
        "docs": OAUTH.get(platform, {}).get("docs", ""),
    }


# --- PKCE / state -----------------------------------------------------------

_pending: dict[str, dict[str, Any]] = {}


def new_authorization_state(platform: str) -> tuple[str, str | None]:
    state = secrets.token_urlsafe(24)
    verifier = None
    if OAUTH.get(platform, {}).get("pkce"):
        verifier = secrets.token_urlsafe(48)
    _pending[state] = {
        "platform": platform,
        "verifier": verifier,
        "created_at": time.time(),
    }
    # Drop old pending states.
    now = time.time()
    for key in [k for k, v in _pending.items() if now - v["created_at"] > 600]:
        _pending.pop(key, None)
    return state, verifier


def consume_state(state: str, platform: str | None = None) -> tuple[str, str | None]:
    """Consume a one-time state; returns ``(platform, verifier)``."""
    entry = _pending.pop(state, None)
    if not entry:
        raise SocialAuthError("Estado OAuth inválido ou expirado. Tente iniciar a conexão novamente.")
    if platform and entry["platform"] != platform:
        raise SocialAuthError("Estado OAuth não corresponde à plataforma.")
    if time.time() - entry["created_at"] > 600:
        raise SocialAuthError("Estado OAuth expirado. Tente novamente.")
    return entry["platform"], entry.get("verifier")


def pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def build_authorize_url(platform: str, client_id: str, redirect_uri: str, state: str, verifier: str | None) -> str:
    spec = OAUTH.get(platform)
    if not spec:
        raise SocialAuthError(f"Plataforma não suportada: {platform}")
    if not client_id:
        raise SocialAuthError(f"Configure o Client ID do {spec['label']} antes de conectar.")
    params: dict[str, Any] = {
        "response_type": "code",
        spec["client_id_key"]: client_id,
        "redirect_uri": redirect_uri,
        "scope": " ".join(spec["scopes"]),
        "state": state,
    }
    params.update(spec.get("extra_auth", {}))
    if verifier and spec.get("pkce"):
        params["code_challenge"] = pkce_challenge(verifier)
        params["code_challenge_method"] = "S256"
    return f"{spec['authorize']}?{urlencode(params)}"


# --- Token exchange / refresh ----------------------------------------------

def _http_post(url: str, *, data: dict[str, Any], headers: dict[str, str] | None = None) -> dict[str, Any]:
    try:
        r = httpx.post(url, data=data, headers=headers, timeout=TIMEOUT)
    except httpx.HTTPError as e:
        raise SocialAuthError(f"Não foi possível contatar o servidor de autorização: {e}") from e
    if r.status_code >= 400:
        raise SocialAuthError(f"Servidor de autorização retornou HTTP {r.status_code}: {_error_detail(r)}")
    try:
        return r.json()
    except Exception as e:
        raise SocialAuthError("Resposta inválida do servidor de autorização.") from e


def _error_detail(response: httpx.Response) -> str:
    try:
        body = response.json()
        for key in ("error_description", "error", "message"):
            if isinstance(body, dict) and body.get(key):
                return str(body[key])[:300]
    except Exception:
        pass
    return (response.text or "")[:300]


def _token_set(data: dict[str, Any]) -> TokenSet:
    access = data.get("access_token")
    if not access:
        raise SocialAuthError("O servidor não devolveu um access_token.")
    refresh = data.get("refresh_token")
    if isinstance(refresh, dict):
        refresh = refresh.get("token") or refresh.get("refresh_token")
    expires = data.get("expires_in")
    try:
        expires = int(expires) if expires is not None else None
    except (TypeError, ValueError):
        expires = None
    scope = data.get("scope")
    if isinstance(scope, list):
        scope = ",".join(scope)
    return TokenSet(str(access), str(refresh) if refresh else None, expires, str(scope) if scope else None)


def exchange_code(platform: str, code: str, cfg: dict[str, str], redirect_uri: str, verifier: str | None) -> TokenSet:
    spec = OAUTH.get(platform)
    if not spec:
        raise SocialAuthError(f"Plataforma não suportada: {platform}")
    secret = cfg.get("client_secret", "")
    if not secret:
        raise SocialAuthError(f"Configure o Client Secret do {spec['label']} antes de conectar.")
    cid = spec["client_id_key"]
    cs = spec["client_secret_key"]

    if platform == "youtube":
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            cid: cfg.get("client_id", ""),
            cs: secret,
        }
        return _token_set(_http_post(spec["token"], data=data))

    if platform == "tiktok":
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_key": cfg.get("client_id", ""),
            "client_secret": secret,
        }
        if verifier:
            data["code_verifier"] = verifier
        return _token_set(_http_post(spec["token"], data=data))

    if platform == "instagram":
        data = {
            "client_id": cfg.get("client_id", ""),
            "client_secret": secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        }
        tokens = _token_set(_http_post(spec["token"], data=data))
        # Upgrade short-lived token to a long-lived one when possible.
        try:
            r = httpx.get(
                "https://graph.facebook.com/v20.0/oauth/access_token",
                params={
                    "grant_type": "fb_exchange_token",
                    "client_id": cfg.get("client_id", ""),
                    "client_secret": secret,
                    "fb_exchange_token": tokens.access_token,
                },
                timeout=TIMEOUT,
            )
            if r.status_code == 200:
                upgraded = _token_set(r.json())
                upgraded.refresh_token = upgraded.refresh_token or tokens.refresh_token
                return upgraded
        except Exception:
            pass
        return tokens

    # X (Twitter) uses HTTP Basic with client_id:client_secret.
    basic = base64.b64encode(f"{cfg.get('client_id','')}:{secret}".encode()).decode()
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "code_verifier": verifier or "",
    }
    return _token_set(_http_post(
        spec["token"], data=data, headers={"Authorization": f"Basic {basic}"}
    ))


def refresh_access_token(platform: str, refresh_token: str, cfg: dict[str, str]) -> TokenSet:
    spec = OAUTH.get(platform)
    if not spec:
        raise SocialAuthError(f"Plataforma não suportada: {platform}")
    if platform == "youtube":
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": cfg.get("client_id", ""),
            "client_secret": cfg.get("client_secret", ""),
        }
        tokens = _token_set(_http_post(spec["token"], data=data))
        tokens.refresh_token = tokens.refresh_token or refresh_token
        return tokens
    if platform == "tiktok":
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_key": cfg.get("client_id", ""),
            "client_secret": cfg.get("client_secret", ""),
        }
        tokens = _token_set(_http_post(spec["token"], data=data))
        tokens.refresh_token = tokens.refresh_token or refresh_token
        return tokens
    if platform == "instagram":
        data = {
            "grant_type": "fb_exchange_token",
            "client_id": cfg.get("client_id", ""),
            "client_secret": cfg.get("client_secret", ""),
            "fb_exchange_token": refresh_token,
        }
        tokens = _token_set(_http_post(spec["token"], data=data))
        tokens.refresh_token = tokens.refresh_token or refresh_token
        return tokens
    basic = base64.b64encode(
        f"{cfg.get('client_id','')}:{cfg.get('client_secret','')}".encode()
    ).decode()
    data = {"grant_type": "refresh_token", "refresh_token": refresh_token}
    tokens = _token_set(_http_post(spec["token"], data=data, headers={"Authorization": f"Basic {basic}"}))
    tokens.refresh_token = tokens.refresh_token or refresh_token
    return tokens


# --- Token verification ----------------------------------------------------

def verify_token(platform: str, access_token: str) -> Profile:
    if not access_token:
        raise SocialAuthError("Token de acesso não configurado.")
    spec = OAUTH.get(platform)
    label = spec["label"] if spec else platform
    headers = {"Authorization": f"Bearer {access_token}"}
    try:
        if platform == "youtube":
            r = httpx.get(
                "https://www.googleapis.com/youtube/v3/channels",
                params={"part": "snippet", "mine": "true"},
                headers=headers,
                timeout=TIMEOUT,
            )
        elif platform == "tiktok":
            r = httpx.get(
                "https://open.tiktokapis.com/v2/user/info/",
                params={"fields": "open_id,display_name"},
                headers=headers,
                timeout=TIMEOUT,
            )
        elif platform == "instagram":
            r = httpx.get(
                "https://graph.facebook.com/me",
                params={"fields": "id,name", "access_token": access_token},
                timeout=TIMEOUT,
            )
        elif platform == "twitter":
            r = httpx.get("https://api.twitter.com/2/users/me", headers=headers, timeout=TIMEOUT)
        else:
            raise SocialAuthError(f"Plataforma não suportada: {platform}")
    except httpx.HTTPError as e:
        raise SocialAuthError(f"Não foi possível validar o token no {label}: {e}") from e

    if r.status_code in (401, 403):
        raise SocialAuthError(f"Token inválido, expirado ou sem permissão no {label} (HTTP {r.status_code}).")
    if r.status_code >= 400:
        raise SocialAuthError(f"{label} retornou HTTP {r.status_code}: {_error_detail(r)}")
    try:
        body = r.json()
    except Exception as e:
        raise SocialAuthError(f"{label} devolveu uma resposta inválida.") from e
    if isinstance(body.get("error"), dict):
        raise SocialAuthError(f"Erro do {label}: {_error_detail(r)}")
    items = body.get("items") or []
    user = body.get("data") or body
    if isinstance(user, dict) and isinstance(user.get("user"), dict):
        user = user["user"]
    if platform == "youtube":
        if not items:
            raise SocialAuthError("O token é válido, mas não encontrou nenhum canal associado.")
        item = items[0]
        return Profile(account_id=item.get("id"), account_name=(item.get("snippet") or {}).get("title"))
    return Profile(
        account_id=str(user.get("id") or user.get("open_id") or "") or None,
        account_name=str(user.get("name") or user.get("display_name") or user.get("username") or "") or None,
    )

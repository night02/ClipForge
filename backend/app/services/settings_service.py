from __future__ import annotations

import json
from sqlalchemy.orm import Session

from app.core.secure_store import decrypt, encrypt
from app.models.setting import Setting
from app.schemas.settings import AIProviderConfig, AIProviderConfigPublic

AI_SETTINGS_KEY = "ai.provider"


def _mask_key(key: str) -> bool:
    return bool(key and key.strip())


def get_ai_config(db: Session) -> AIProviderConfig:
    row = db.get(Setting, AI_SETTINGS_KEY)
    if not row:
        return AIProviderConfig()
    try:
        data = json.loads(row.value_json)
        # Legacy installs stored the raw key: decrypt() returns it unchanged,
        # and it gets re-encrypted on the next save.
        data["api_key"] = decrypt(data.get("api_key", ""))
        return AIProviderConfig(**data)
    except Exception:
        return AIProviderConfig()


def save_ai_config(db: Session, cfg: AIProviderConfig) -> AIProviderConfigPublic:
    # Empty field in the UI means "keep the current key".
    key = (cfg.api_key or "").strip() or get_ai_config(db).api_key
    saved_cfg = cfg.model_copy(update={"api_key": key})
    payload = saved_cfg.model_dump()
    payload["api_key"] = encrypt(key)
    encoded = json.dumps(payload, ensure_ascii=False)
    row = db.get(Setting, AI_SETTINGS_KEY)
    if row is None:
        row = Setting(key=AI_SETTINGS_KEY, value_json=encoded)
        db.add(row)
    else:
        row.value_json = encoded
    db.commit()
    return to_public(saved_cfg)


def to_public(cfg: AIProviderConfig) -> AIProviderConfigPublic:
    return AIProviderConfigPublic(
        provider=cfg.provider,
        base_url=cfg.base_url,
        model=cfg.model,
        temperature=cfg.temperature,
        max_tokens=cfg.max_tokens,
        timeout=cfg.timeout,
        fallback_model=cfg.fallback_model,
        has_api_key=_mask_key(cfg.api_key),
    )

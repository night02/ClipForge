from __future__ import annotations

import json
from sqlalchemy.orm import Session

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
        return AIProviderConfig(**data)
    except Exception:
        return AIProviderConfig()


def save_ai_config(db: Session, cfg: AIProviderConfig) -> AIProviderConfigPublic:
    row = db.get(Setting, AI_SETTINGS_KEY)
    payload = cfg.model_dump()
    # Never store empty key as nullish weirdness; keep string.
    if row is None:
        row = Setting(key=AI_SETTINGS_KEY, value_json=json.dumps(payload))
        db.add(row)
    else:
        row.value_json = json.dumps(payload)
    db.commit()
    return to_public(cfg)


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

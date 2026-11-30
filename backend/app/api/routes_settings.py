from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.settings import AIProviderConfig, AIProviderConfigPublic
from app.services import settings_service

router = APIRouter()


@router.get("/settings/ai", response_model=AIProviderConfigPublic)
def get_ai_settings(db: Session = Depends(get_db)):
    cfg = settings_service.get_ai_config(db)
    return settings_service.to_public(cfg)


@router.put("/settings/ai", response_model=AIProviderConfigPublic)
def put_ai_settings(payload: AIProviderConfig, db: Session = Depends(get_db)):
    return settings_service.save_ai_config(db, payload)

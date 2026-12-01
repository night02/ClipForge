from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.services.ai_service import AIServiceError, chat_completion_json, list_models
from app.services.settings_service import get_ai_config

router = APIRouter()


@router.get("/settings/ai/models")
def list_ai_models(db: Session = Depends(get_db)):
    cfg = get_ai_config(db)
    try:
        return {"models": list_models(cfg)}
    except AIServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/settings/ai/test")
def test_ai(db: Session = Depends(get_db)):
    cfg = get_ai_config(db)
    try:
        data = chat_completion_json(cfg, "Responda apenas JSON.", 'Retorne {"ok": true, "message": "conexao ok"}')
        return {"ok": True, "response": data}
    except AIServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.clip import Clip
from app.services.subtitle_service import STYLES, generate_ass

router = APIRouter()


@router.get("/clips/{clip_id}/subtitles")
def get_clip_subtitles(
    clip_id: int,
    style: str = "classic",
    width: int = 1080,
    height: int = 1920,
    db: Session = Depends(get_db),
):
    clip = db.get(Clip, clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    if style not in STYLES:
        raise HTTPException(status_code=400, detail=f"Unknown style: {style}. Available: {list(STYLES.keys())}")
    content = generate_ass(db, clip, style_name=style, width=width, height=height)
    return PlainTextResponse(content, media_type="text/plain; charset=utf-8")


@router.get("/subtitles/styles")
def list_subtitle_styles():
    return {
        "styles": [
            {"name": k, "description": {
                "classic": "Texto branco com contorno preto",
                "viral": "Palavras destacadas em amarelo (estilo viral)",
                "neon": "Palavras destacadas em roxo com brilho neon",
                "minimalist": "Legenda discreta sem contorno",
                "dynamic": "Palavras animadas individualmente com fade",
            }.get(k, k)}
            for k in STYLES.keys()
        ]
    }

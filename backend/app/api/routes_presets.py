from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.preset import Preset

router = APIRouter()


class PresetIn(BaseModel):
    name: str
    description: str | None = None
    aspect: str = "9:16"
    subtitle_style: str | None = "viral"
    enable_face_tracking: bool = False
    resolution: str = "1080p"


class PresetOut(BaseModel):
    id: int
    name: str
    description: str | None
    aspect: str
    subtitle_style: str | None
    enable_face_tracking: bool
    resolution: str
    created_at: str


def _to_out(p: Preset) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "aspect": p.aspect,
        "subtitle_style": p.subtitle_style,
        "enable_face_tracking": bool(p.enable_face_tracking),
        "resolution": p.resolution,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


@router.get("/presets")
def list_presets(db: Session = Depends(get_db)):
    rows = db.query(Preset).order_by(Preset.created_at.desc()).all()
    return [_to_out(r) for r in rows]


@router.post("/presets", status_code=201)
def create_preset(payload: PresetIn, db: Session = Depends(get_db)):
    if not payload.name.strip():
        raise HTTPException(status_code=400, detail="Nome obrigatório")
    p = Preset(
        name=payload.name.strip(),
        description=payload.description,
        aspect=payload.aspect,
        subtitle_style=payload.subtitle_style,
        enable_face_tracking=payload.enable_face_tracking,
        resolution=payload.resolution,
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return _to_out(p)


@router.delete("/presets/{preset_id}")
def delete_preset(preset_id: int, db: Session = Depends(get_db)):
    p = db.get(Preset, preset_id)
    if not p:
        raise HTTPException(status_code=404, detail="Preset não encontrado")
    db.delete(p)
    db.commit()
    return {"deleted": True}

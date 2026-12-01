from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, ConfigDict, Field


class ClipOut(BaseModel):
    id: int
    project_id: int
    video_id: int | None
    title: str
    description: str | None
    category: str | None
    rationale: str | None
    score: float | None
    start_sec: float
    end_sec: float
    transcript_text: str | None
    status: str
    output_path: str | None
    thumbnail_path: str | None
    aspect: str
    subtitle_style: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClipUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    start_sec: float | None = None
    end_sec: float | None = None
    subtitle_style: str | None = None
    aspect: str | None = None

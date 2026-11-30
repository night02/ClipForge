from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    source_type: str = "upload"
    source_url: str | None = None
    language: str = "auto"
    target_aspect: str = "9:16"


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str | None
    status: str
    source_type: str
    source_url: str | None
    language: str
    target_aspect: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

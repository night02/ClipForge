from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict


class JobOut(BaseModel):
    id: int
    project_id: int | None
    video_id: int | None
    type: str
    status: str
    progress: float
    stage: str | None
    message: str | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

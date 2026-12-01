from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class LiveSession(Base):
    __tablename__ = "live_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    platform: Mapped[str] = mapped_column(String(50), default="generic")
    status: Mapped[str] = mapped_column(String(30), default="idle", index=True)  # idle, recording, paused, stopped, error
    output_dir: Mapped[str | None] = mapped_column(Text, nullable=True)
    recording_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0)
    buffer_minutes: Mapped[int] = mapped_column(Integer, default=10)
    chunk_duration_sec: Mapped[float] = mapped_column(Float, default=30.0)
    transcript_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    moments_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON list of detected moments
    clips_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON list of suggested clips
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    pid: Mapped[int | None] = mapped_column(Integer, nullable=True)  # FFmpeg process PID
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(__import__("datetime").timezone.utc), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(__import__("datetime").timezone.utc), onupdate=lambda: datetime.now(__import__("datetime").timezone.utc), nullable=False)

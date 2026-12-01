from __future__ import annotations

import os
import sys as _sys
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

if getattr(_sys, "frozen", False):
    # PyInstaller: use a persistent directory instead of the temp extraction dir
    _local = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    ROOT_DIR = Path(_local) / "ClipForge"
else:
    ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="ClipForge", alias="CLIPFORGE_APP_NAME")
    host: str = Field(default="127.0.0.1", alias="CLIPFORGE_HOST")
    port: int = Field(default=8765, alias="CLIPFORGE_PORT")
    debug: bool = Field(default=False, alias="CLIPFORGE_DEBUG")
    secret_key: str = Field(default="change-me-in-local-env", alias="CLIPFORGE_SECRET_KEY")

    storage_dir: str = Field(default="", alias="CLIPFORGE_STORAGE_DIR")
    database_url: str = Field(default="", alias="CLIPFORGE_DATABASE_URL")
    cors_origins: str = Field(
        default="http://localhost:8765,http://127.0.0.1:8765,http://localhost:5173",
        alias="CLIPFORGE_CORS_ORIGINS",
    )

    # AI defaults/fallbacks (UI config stored in DB is authoritative)
    ai_provider: str = Field(default="openai-compatible", alias="CLIPFORGE_AI_PROVIDER")
    ai_base_url: str = Field(default="", alias="CLIPFORGE_AI_BASE_URL")
    ai_api_key: str = Field(default="", alias="CLIPFORGE_AI_API_KEY")
    ai_model: str = Field(default="", alias="CLIPFORGE_AI_MODEL")
    ai_timeout: int = Field(default=120, alias="CLIPFORGE_AI_TIMEOUT")

    max_concurrent_jobs: int = Field(default=1, alias="CLIPFORGE_MAX_CONCURRENT_JOBS")
    default_preset: str = Field(default="balanced", alias="CLIPFORGE_DEFAULT_PRESET")
    whisper_model: str = Field(default="small", alias="CLIPFORGE_WHISPER_MODEL")
    whisper_device: str = Field(default="cpu", alias="CLIPFORGE_WHISPER_DEVICE")
    whisper_compute_type: str = Field(default="int8", alias="CLIPFORGE_WHISPER_COMPUTE_TYPE")

    @field_validator("port")
    @classmethod
    def _port_range(cls, v: int) -> int:
        if not (1 <= v <= 65535):
            raise ValueError("Port out of range")
        return v

    @property
    def root_dir(self) -> Path:
        return ROOT_DIR

    @property
    def backend_dir(self) -> Path:
        return ROOT_DIR / "backend"

    @property
    def frontend_dir(self) -> Path:
        import sys as _sys

        if getattr(_sys, "frozen", False):
            meipass = getattr(_sys, "_MEIPASS", None)
            if meipass:
                p = Path(meipass) / "frontend"
                if p.exists():
                    return p
        return ROOT_DIR / "frontend"

    @property
    def resolved_storage_dir(self) -> Path:
        if self.storage_dir:
            p = Path(self.storage_dir).expanduser()
            if not p.is_absolute():
                p = (ROOT_DIR / p).resolve()
            return p
        return ROOT_DIR / "storage"

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        db_path = ROOT_DIR / "database" / "clipforge.db"
        return f"sqlite:///{db_path.as_posix()}"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def ensure_dirs(self) -> None:
        storage = self.resolved_storage_dir
        for sub in ["originals", "clips", "thumbnails", "audio", "projects", "temp"]:
            (storage / sub).mkdir(parents=True, exist_ok=True)
        (ROOT_DIR / "database").mkdir(parents=True, exist_ok=True)
        (ROOT_DIR / "logs").mkdir(parents=True, exist_ok=True)
        (ROOT_DIR / "config").mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()

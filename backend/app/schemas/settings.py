from __future__ import annotations

from pydantic import BaseModel, Field


class AIProviderConfig(BaseModel):
    provider: str = "openai-compatible"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    temperature: float | None = Field(default=0.3, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=1)
    timeout: int = Field(default=120, ge=5, le=600)
    fallback_model: str = ""


class AIProviderConfigPublic(BaseModel):
    provider: str
    base_url: str
    model: str
    temperature: float | None
    max_tokens: int | None
    timeout: int
    fallback_model: str
    has_api_key: bool

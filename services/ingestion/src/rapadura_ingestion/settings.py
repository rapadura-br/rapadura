"""Runtime configuration: `RAPADURA_*` variables, validated at startup (arch-spine conventions, INV-7)."""

from __future__ import annotations

from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Credentials never live here: S3 keys come from the standard AWS_* variables read by boto3."""

    model_config = SettingsConfigDict(env_prefix="RAPADURA_", extra="ignore", frozen=True, hide_input_in_errors=True)

    storage_uri: str = Field(min_length=1)
    ceap_base_url: str = "https://www.camara.leg.br/cotas"
    ceap_years: int = Field(default=4, ge=1, le=30)

    @field_validator("storage_uri")
    @classmethod
    def _storage_scheme(cls, value: str) -> str:
        if urlparse(value).scheme not in {"file", "s3"}:
            raise ValueError("RAPADURA_STORAGE_URI must be file://... or s3://...")
        return value

    @field_validator("ceap_base_url")
    @classmethod
    def _http_only(cls, value: str) -> str:
        if urlparse(value).scheme not in {"http", "https"}:
            raise ValueError("RAPADURA_CEAP_BASE_URL must be http:// or https://")
        return value.rstrip("/")

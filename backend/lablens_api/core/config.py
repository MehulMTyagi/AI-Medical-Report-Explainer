from functools import cached_property
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="LABLENS_",
        extra="ignore",
    )

    env: str = "development"
    app_name: str = "LabLens AI API"
    log_level: str = "INFO"
    secret_key: str = Field(default="change-this-development-secret", min_length=16)
    encryption_key: str | None = None
    database_url: str = "sqlite:///./data/lablens.db"
    storage_provider: str = "local"
    storage_dir: Path = Path("./data/private-reports")
    s3_bucket: str | None = None
    s3_region: str = "us-east-1"
    s3_endpoint_url: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    max_upload_mb: int = 12
    access_token_minutes: int = 45
    allowed_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    rate_limit_enabled: bool = True
    login_rate_limit: int = 8
    login_rate_limit_window_seconds: int = 300
    upload_rate_limit: int = 20
    upload_rate_limit_window_seconds: int = 3600
    ai_provider: str = "local"
    openai_api_key: str | None = None
    openai_model: str = "gpt-5-mini"
    tesseract_cmd: str | None = None

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @cached_property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()

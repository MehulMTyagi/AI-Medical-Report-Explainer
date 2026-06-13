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
    secret_key: str = Field(default="change-this-development-secret", min_length=16)
    encryption_key: str | None = None
    database_url: str = "sqlite:///./data/lablens.db"
    storage_dir: Path = Path("./data/private-reports")
    max_upload_mb: int = 12
    access_token_minutes: int = 45
    allowed_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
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

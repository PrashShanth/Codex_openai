"""Environment-backed application settings."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, loaded from environment variables or a .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    github_api_url: str = "https://api.github.com"
    github_token: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str | None = None
    request_timeout_seconds: float = Field(default=25.0, gt=0, le=120)
    max_source_files: int = Field(default=5, ge=0, le=5)
    max_file_chars: int = Field(default=4_000, ge=500, le=20_000)
    max_ai_input_chars: int = Field(default=32_000, ge=2_000, le=100_000)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings instance."""

    return Settings()

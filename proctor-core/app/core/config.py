"""API Configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class APISettings(BaseSettings):
    """API Platform settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # === Application ===
    app_name: str = "PROCTOR API"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/v1"
    debug: bool = False
    env: Literal["development", "staging", "production"] = "development"

    # === Server ===
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = Field(default=1, ge=1, le=32)

    # === Database ===
    database_url: PostgresDsn | str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/proctor",
        alias="DATABASE_URL",
    )
    db_pool_size: int = Field(default=5, ge=1, le=100)
    db_max_overflow: int = Field(default=10, ge=0, le=100)

    # === Redis (Cache & Rate Limiting) ===
    redis_url: RedisDsn | str | None = Field(default=None, alias="REDIS_URL")

    # === Security ===
    api_key_header: str = "X-API-Key"
    admin_api_key: str = Field(default="", alias="ADMIN_API_KEY")
    encryption_key: str = Field(default="", alias="ENCRYPTION_KEY")

    # === Rate Limiting ===
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = Field(default=60, ge=1, le=1000)
    rate_limit_burst: int = Field(default=10, ge=1, le=100)

    # === CORS ===
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "https://app.orthogonal.io"]
    )
    cors_allow_credentials: bool = True

    # === File Upload ===
    max_upload_size_mb: int = Field(default=25, ge=1, le=100)
    allowed_file_types: list[str] = Field(
        default=["application/pdf", "image/png", "image/jpeg", "image/webp"]
    )

    # === Timeouts ===
    request_timeout_seconds: int = Field(default=300, ge=30, le=600)
    
    # === LLM Providers ===
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")

    # === Logging ===
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["console", "json"] = "console"

    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.env == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.env == "production"

    @property
    def max_upload_size_bytes(self) -> int:
        """Get max upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> APISettings:
    """Get cached settings instance."""
    return APISettings()


settings = get_settings()

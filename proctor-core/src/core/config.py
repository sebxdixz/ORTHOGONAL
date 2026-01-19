"""Configuration management using Pydantic Settings."""

from decimal import Decimal
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="PROCTOR_",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Environment ---
    env: Literal["development", "staging", "production"] = "development"

    # --- Logging ---
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["console", "json"] = "console"

    # --- LLM Providers (sin prefix PROCTOR_) ---
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")

    # --- Supabase ---
    supabase_url: str = Field(default="", alias="SUPABASE_URL")
    supabase_key: str = Field(default="", alias="SUPABASE_KEY")

    # --- Human-in-the-Loop ---
    human_approval_enabled: bool = True

    # --- Thresholds ---
    discrepancy_threshold: float = Field(
        default=0.05,
        ge=0.0,
        le=1.0,
        description="Porcentaje de diferencia para marcar como discrepancia (0.05 = 5%)",
    )
    auto_approve_limit: Decimal = Field(
        default=Decimal("1000.00"),
        ge=0,
        description="Monto máximo para auto-aprobación sin revisión humana",
    )
    critical_threshold: Decimal = Field(
        default=Decimal("10000.00"),
        ge=0,
        description="Monto que dispara alerta crítica",
    )

    # --- Timeouts ---
    erp_timeout: int = Field(default=30, ge=1, le=300)
    ocr_timeout: int = Field(default=60, ge=1, le=600)
    llm_timeout: int = Field(default=120, ge=1, le=600)

    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.env == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.env == "production"


# Singleton instance
settings = Settings()

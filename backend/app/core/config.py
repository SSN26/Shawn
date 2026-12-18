"""Environment-aware configuration for the Shawn ($hawn) platform."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
SHAWN_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Typed application settings across local, test, UAT, and production."""

    model_config = SettingsConfigDict(
        env_file=os.getenv("SHAWN_ENV_FILE", str(SHAWN_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Shawn"
    app_display_name: str = "$hawn"
    environment: Literal["local", "test", "uat", "production"] = "local"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3007",
            "http://127.0.0.1:3007",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8081",
        ]
    )

    # Database (PostgreSQL in UAT/Prod, SQLite fallback supported for isolated local/test)
    database_url: str = f"sqlite:///{(BASE_DIR / 'shawn_local.db').as_posix()}"
    database_echo: bool = False

    # Redis & RabbitMQ (graceful in-memory fallback when disabled in isolated test/dev)
    redis_url: str = "redis://localhost:6379/0"
    redis_enabled: bool = False
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672//"
    rabbitmq_enabled: bool = False

    # Security & Cryptography
    jwt_secret_key: str = "shawn-dev-jwt-secret-change-in-production-32bytes"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    credentials_encryption_key: str = ""  # Base64 Fernet key; auto-derived in dev if unset
    webhook_hmac_secret: str = "shawn-dev-webhook-hmac-secret-change-in-prod"
    rate_limit_requests_per_minute: int = 120
    pin_max_failed_attempts: int = 5
    pin_lockout_minutes: int = 15

    # Proprietary AI & Voice Engine (Zero OpenAI)
    ai_model_dir: str = str((SHAWN_ROOT / "ml" / "models" / "registry").as_posix())
    ai_confidence_threshold: float = 0.62
    ai_clarification_threshold: float = 0.45
    voice_stt_backend: Literal["vosk", "nemo", "wav2vec2", "local_hybrid"] = "local_hybrid"
    voice_tts_backend: Literal["piper", "windows_sapi", "local_synth"] = "local_synth"
    voice_sample_rate: int = 16000
    vosk_model_path: str = str((SHAWN_ROOT / "ml" / "models" / "vosk" / "vosk-model-small-en-us-0.15").as_posix())
    piper_model_path: str = ""

    # Payment Engine
    default_currency: str = "USD"
    supported_currencies: list[str] = Field(default_factory=lambda: ["USD", "ZiG", "ZAR"])
    platform_fee_percent: str = "1.50"  # Decimal percentage
    platform_fee_min_usd: str = "0.25"
    high_value_alert_threshold_usd: str = "1000.00"
    sandbox_mode: bool = True

    # Data Retention
    audit_retention_days: int = 2555  # ~7 years for financial compliance
    conversation_retention_days: int = 365


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()

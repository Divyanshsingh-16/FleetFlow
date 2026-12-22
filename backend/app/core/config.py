from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "FleetFlow"
    environment: Literal["development", "test", "staging", "production"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    cors_origins: str = "http://localhost:4200"

    database_url: str = "postgresql+psycopg://fleetflow:fleetflow_dev@localhost:5432/fleetflow"
    test_database_url: str = "postgresql+psycopg://fleetflow:fleetflow_dev@localhost:5432/fleetflow_test"

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    upload_dir: str = "./uploads"
    max_upload_mb: int = 10

    gps_offline_threshold_seconds: int = 120
    gps_retention_days: int = 180
    gps_ingest_rate_limit_per_minute: int = 120

    map_provider: str = "leaflet"
    maps_api_key: str = ""

    email_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@fleetflow.local"
    sms_enabled: bool = False
    sms_provider: str = ""
    sms_api_key: str = ""

    rate_limit_enabled: bool = True
    auth_rate_limit_per_minute: int = 20
    api_rate_limit_per_minute: int = 300

    seed_dev_data: bool = False

    @field_validator("secret_key")
    @classmethod
    def _secret_not_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("SECRET_KEY must not be empty")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

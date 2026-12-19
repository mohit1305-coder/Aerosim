"""Application configuration loaded from environment variables."""

from functools import lru_cache
import json
import os
from pathlib import Path
from typing import List


def _load_dotenv_if_present() -> None:
    """Load key=value pairs from .env if present and not already in os.environ."""
    for candidate in [Path.cwd() / ".env", Path(__file__).resolve().parents[3] / ".env"]:
        if candidate.is_file():
            for raw_line in candidate.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                os.environ.setdefault(key, value)
            break


_load_dotenv_if_present()


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_list(value: str | None, default: List[str]) -> List[str]:
    if not value:
        return default
    raw = value.strip()
    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(item) for item in parsed]
        except json.JSONDecodeError:
            pass
    return [item.strip() for item in raw.split(",") if item.strip()]


class Settings:
    """Centralized runtime settings for AeroSim backend and workers."""

    def __init__(self) -> None:
        self.APP_NAME: str = os.getenv("APP_NAME", "AeroSim")
        self.APP_ENV: str = os.getenv("APP_ENV", "development")
        self.DEBUG: bool = _parse_bool(os.getenv("DEBUG"), True)
        self.API_V1_PREFIX: str = os.getenv("API_V1_PREFIX", "/api/v1")

        # Security
        self.JWT_SECRET_KEY: str = os.getenv(
            "JWT_SECRET_KEY", "DEV_ONLY_INSECURE_SECRET_REPLACE_IN_PRODUCTION_64CHARS"
        )
        self.JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
        self.ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
        )
        self.REFRESH_TOKEN_EXPIRE_DAYS: int = int(
            os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")
        )
        self.PASSWORD_RESET_EXPIRE_MINUTES: int = int(
            os.getenv("PASSWORD_RESET_EXPIRE_MINUTES", "30")
        )

        # CORS
        self.CORS_ORIGINS: List[str] = _parse_list(
            os.getenv("CORS_ORIGINS"),
            ["http://localhost:5173", "http://127.0.0.1:5173"],
        )

        # Database
        self.DATABASE_URL: str = os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://aerosim:aerosim_dev_password@localhost:5432/aerosim",
        )

        # Redis & Celery
        self.REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.CELERY_BROKER_URL: str = os.getenv(
            "CELERY_BROKER_URL", "redis://localhost:6379/1"
        )
        self.CELERY_RESULT_BACKEND: str = os.getenv(
            "CELERY_RESULT_BACKEND", "redis://localhost:6379/2"
        )

        # Object Storage
        self.STORAGE_BACKEND: str = os.getenv("STORAGE_BACKEND", "local")
        self.LOCAL_STORAGE_PATH: str = os.getenv(
            "LOCAL_STORAGE_PATH",
            str(Path(__file__).resolve().parents[2] / "local_storage"),
        )
        self.S3_ENDPOINT_URL: str = os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
        self.S3_ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY", "minioadmin")
        self.S3_SECRET_KEY: str = os.getenv("S3_SECRET_KEY", "minioadmin")
        self.S3_BUCKET_NAME: str = os.getenv("S3_BUCKET_NAME", "aerosim-artifacts")
        self.S3_REGION: str = os.getenv("S3_REGION", "us-east-1")
        self.MAX_GEOMETRY_UPLOAD_MB: int = int(
            os.getenv("MAX_GEOMETRY_UPLOAD_MB", "100")
        )

        # CFD
        self.CFD_EXECUTION_MODE: str = os.getenv("CFD_EXECUTION_MODE", "auto")
        self.CFD_WORKDIR: str = os.getenv("CFD_WORKDIR", "/tmp/aerosim_cfd")
        self.CFD_MAX_CORES: int = int(os.getenv("CFD_MAX_CORES", "4"))
        self.CFD_MEMORY_LIMIT_GB: int = int(os.getenv("CFD_MEMORY_LIMIT_GB", "8"))
        self.CFD_TIMEOUT_SECONDS: int = int(os.getenv("CFD_TIMEOUT_SECONDS", "3600"))
        self.OPENFOAM_DOCKER_IMAGE: str = os.getenv(
            "OPENFOAM_DOCKER_IMAGE", "aerosim-cfd:latest"
        )

        # IoT / MQTT
        self.MQTT_BROKER_HOST: str = os.getenv("MQTT_BROKER_HOST", "localhost")
        self.MQTT_BROKER_PORT: int = int(os.getenv("MQTT_BROKER_PORT", "1883"))
        self.MQTT_USERNAME: str = os.getenv("MQTT_USERNAME", "")
        self.MQTT_PASSWORD: str = os.getenv("MQTT_PASSWORD", "")
        self.MQTT_TOPIC_PREFIX: str = os.getenv(
            "MQTT_TOPIC_PREFIX", "aerosim/telemetry"
        )

        # Rate limits
        self.RATE_LIMIT_DEFAULT: str = os.getenv("RATE_LIMIT_DEFAULT", "120/minute")
        self.RATE_LIMIT_AUTH: str = os.getenv("RATE_LIMIT_AUTH", "20/minute")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()


settings = get_settings()

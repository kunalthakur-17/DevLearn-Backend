import json
import os
from functools import lru_cache
from typing import List, Union

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

IS_VERCEL = bool(os.getenv("VERCEL"))


class Settings(BaseSettings):
    APP_NAME: str = "DevLearn API"
    APP_VERSION: str = "2.0.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Cloud MySQL/PostgreSQL in production; /tmp SQLite fallback on Vercel if unset
    DATABASE_URL: str = "sqlite:////tmp/devlearn.db" if IS_VERCEL else "sqlite:///./devlearn.db"

    # JWT Security
    JWT_SECRET_KEY: str = "devlearn-change-this-secret-in-production-2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120

    # CORS (accepts JSON array, comma-separated string, or single URL)
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://dev-learn-frontend-rose.vercel.app",
    ]

    # Default Admin account for /admin dashboard
    DEFAULT_ADMIN_EMAIL: str = "admin@devlearn.dev"
    DEFAULT_ADMIN_USERNAME: str = "admin"
    DEFAULT_ADMIN_PASSWORD: str = "Admin@123"
    DEFAULT_ADMIN_NAME: str = "DevLearn Admin"

    # File upload settings (Vercel serverless filesystem is read-only except /tmp)
    UPLOAD_DIR: str = "/tmp/uploads" if IS_VERCEL else "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 15

    @field_validator("CORS_ORIGINS", mode="after")
    @classmethod
    def parse_cors_origins(cls, value: Union[List[str], str]) -> List[str]:
        if isinstance(value, list):
            origins = [str(v).strip().rstrip("/") for v in value if str(v).strip()]
        else:
            raw = value.strip()
            if not raw:
                origins = ["http://localhost:3000"]
            elif raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                    origins = (
                        [str(v).strip().rstrip("/") for v in parsed if str(v).strip()]
                        if isinstance(parsed, list)
                        else [raw.rstrip("/")]
                    )
                except json.JSONDecodeError:
                    origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
            else:
                origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]

        prod_frontend = "https://dev-learn-frontend-rose.vercel.app"
        if prod_frontend not in origins and "*" not in origins:
            origins.append(prod_frontend)
        return origins

    @field_validator("UPLOAD_DIR", mode="after")
    @classmethod
    def ensure_writable_upload_dir(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if IS_VERCEL and (not cleaned or not cleaned.startswith("/tmp")):
            return "/tmp/uploads"
        return cleaned or "./uploads"

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def ensure_writable_sqlite_on_vercel(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not IS_VERCEL:
            return cleaned or "sqlite:///./devlearn.db"
        invalid_markers = ("CLOUD_HOST", ":PORT/", ":PORT", "USER:PASSWORD", "@127.0.0.1", "@localhost")
        if (
            not cleaned
            or cleaned.startswith("sqlite:///./")
            or any(marker in cleaned for marker in invalid_markers)
        ):
            return "sqlite:////tmp/devlearn.db"
        if cleaned.startswith("postgres://"):
            cleaned = "postgresql+psycopg://" + cleaned[len("postgres://"):]
        elif cleaned.startswith("postgresql://"):
            cleaned = "postgresql+psycopg://" + cleaned[len("postgresql://"):]
        return cleaned

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()

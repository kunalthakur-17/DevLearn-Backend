import os
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "DevLearn API"
    APP_VERSION: str = "2.0.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # PostgreSQL in production/Docker; SQLite fallback for instant local setup/tests
    DATABASE_URL: str = "sqlite:///./devlearn.db"

    # JWT Security
    JWT_SECRET_KEY: str = "devlearn-change-this-secret-in-production-2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Default Admin account for /admin dashboard
    DEFAULT_ADMIN_EMAIL: str = "admin@devlearn.dev"
    DEFAULT_ADMIN_USERNAME: str = "admin"
    DEFAULT_ADMIN_PASSWORD: str = "Admin@123"
    DEFAULT_ADMIN_NAME: str = "DevLearn Admin"

    # File upload settings (Vercel serverless filesystem is read-only except /tmp)
    UPLOAD_DIR: str = "/tmp/uploads" if os.getenv("VERCEL") else "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 15

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()

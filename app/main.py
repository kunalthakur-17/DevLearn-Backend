import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.core.config import get_settings
from app.database.base import Base
from app.database.seed import seed_database
from app.database.session import SessionLocal, active_database_url, engine
from app.routers import admin, articles, auth, categories, comments, resources
from app.routers.resources import get_upload_dir

logger = logging.getLogger("devlearn")
settings = get_settings()

_startup_db_error: str | None = None


def _ensure_resource_file_data_column() -> None:
    """Idempotently add study_resources.file_data on pre-existing databases."""
    inspector = inspect(engine)
    if "study_resources" not in inspector.get_table_names():
        return
    cols = {col["name"] for col in inspector.get_columns("study_resources")}
    if "file_data" not in cols:
        dialect = engine.dialect.name
        col_type = "LONGBLOB" if dialect == "mysql" else ("BYTEA" if dialect == "postgresql" else "BLOB")
        with engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE study_resources ADD COLUMN file_data {col_type} NULL"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _startup_db_error
    _startup_db_error = None
    try:
        Base.metadata.create_all(bind=engine)
        _ensure_resource_file_data_column()
        get_upload_dir()
        db = SessionLocal()
        try:
            seed_database(db)
        finally:
            db.close()
    except Exception as exc:  # pragma: no cover - startup diagnostics
        _startup_db_error = f"{type(exc).__name__}: {exc}"
        logger.exception("Database startup initialization failed: %s", _startup_db_error)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="DevLearn educational blogging platform API (tutorials, interview prep, study resources & /admin CMS).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Health"])
def root():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["Health"])
def health_check():
    db_mode = "sqlite-tmp" if active_database_url.startswith("sqlite:////tmp") else (
        "sqlite-local" if active_database_url.startswith("sqlite") else "external-sql"
    )
    if _startup_db_error:
        return {
            "status": "degraded",
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "database_status": "error",
            "database_mode": db_mode,
            "database_error_type": _startup_db_error.split(":", 1)[0],
            "hint": "Verify DATABASE_URL points to a reachable cloud database (not 127.0.0.1).",
        }
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database_status": "ok",
        "database_mode": db_mode,
    }


app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(categories.router, prefix=settings.API_V1_PREFIX)
app.include_router(articles.router, prefix=settings.API_V1_PREFIX)
app.include_router(comments.router, prefix=settings.API_V1_PREFIX)
app.include_router(resources.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)

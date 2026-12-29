from collections.abc import Generator
import logging

from sqlalchemy import create_engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger("devlearn")
settings = get_settings()


def _build_safe_engine(raw_url: str):
    """Create a SQLAlchemy engine with safe SQLite fallback and pool recycling."""
    try:
        make_url(raw_url)
        url = raw_url
    except Exception as exc:
        logger.warning("Invalid DATABASE_URL (%s); falling back to SQLite.", type(exc).__name__)
        url = "sqlite:////tmp/devlearn.db"

    # SQLite allows multi-thread access in FastAPI; external DBs use a 5s connect timeout
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    elif url.startswith("mysql"):
        connect_args = {"connect_timeout": 5}
    else:
        connect_args = {"connect_timeout": 5}

    return create_engine(
        url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=280,
    ), url


engine, active_database_url = _build_safe_engine(settings.DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

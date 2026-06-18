"""Database setup.

SQLite is used for lightweight persistence of search history. The DB path is
configurable via the ``FINANCE_DB_PATH`` environment variable so it can be
relocated on hosts (e.g. Render) where the default working directory may be
read-only or ephemeral.
"""
import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Resolve the database path. Default to ./data/financial.db relative to the
# current working directory. The data dir is created defensively.
_DEFAULT_DB_PATH = Path("data/financial.db")
_DB_PATH = Path(os.environ.get("FINANCE_DB_PATH", _DEFAULT_DB_PATH))

# Ensure the parent directory exists (works for the default relative path and
# for absolute paths supplied via env).
_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# ``check_same_thread=False`` is required because FastAPI serves requests in a
# thread pool while SQLAlchemy's default SQLite connection is thread-local.
SQLALCHEMY_DATABASE_URL = f"sqlite:///{_DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a scoped DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

"""SQLAlchemy ORM models.

Only search history is persisted. Daily price data is fetched live from
Yahoo Finance on demand (it is large and goes stale, so caching it in SQLite
provides little value for a research tool).
"""
from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.sql import func

from .database import Base


class SearchHistory(Base):
    __tablename__ = "search_history"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, index=True)
    search_date = Column(DateTime, server_default=func.now())

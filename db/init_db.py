"""
Run this once on first setup to create all SQLite tables.
Safe to re-run — uses CREATE IF NOT EXISTS under the hood.

Usage:
    python -m db.init_db
    OR called automatically from main.py lifespan on startup.
"""

from db.database import engine, Base
from db import models  # noqa: F401 — imports needed so Base sees all models
import logging

logger = logging.getLogger(__name__)


def init_db() -> None:
    logger.info("Initialising database tables...")
    Base.metadata.create_all(bind=engine)
    logger.info("Database ready.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
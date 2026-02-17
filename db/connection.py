"""
Database connection manager for Weather Watcher.
Provides a context-manager-based SQLite connection.
"""

import sqlite3
from contextlib import contextmanager
from config.settings import DB_PATH, logger


@contextmanager
def get_connection(db_path=None):
    """
    Yield a SQLite connection with WAL mode and foreign-key support.
    Automatically commits on success or rolls back on error.
    """
    path = db_path or str(DB_PATH)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.row_factory = sqlite3.Row          # dict-like row access
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        logger.exception("Database transaction rolled back")
        raise
    finally:
        conn.close()

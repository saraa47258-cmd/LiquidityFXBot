"""
Forex Signal Bot - SQLite Storage Layer
Handles all database operations for signal persistence and querying.
"""
import sqlite3
import logging
from datetime import datetime, timezone
from typing import Optional

import config

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
#  SCHEMA
# ──────────────────────────────────────────────
_SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id       TEXT    NOT NULL UNIQUE,
    pair            TEXT    NOT NULL,
    direction       TEXT    NOT NULL,
    entry           TEXT    NOT NULL,
    sl              TEXT    NOT NULL,
    tp1             TEXT    NOT NULL,
    tp2             TEXT    NOT NULL,
    tp3             TEXT    NOT NULL,
    created_utc     TEXT    NOT NULL,
    sent            INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_signal_id   ON signals(signal_id);
CREATE INDEX IF NOT EXISTS idx_pair_dir    ON signals(pair, direction);
CREATE INDEX IF NOT EXISTS idx_created     ON signals(created_utc);
"""


def _connect() -> sqlite3.Connection:
    """Return a connection with row-factory enabled."""
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    """Create tables if they do not exist."""
    with _connect() as conn:
        conn.executescript(_SCHEMA)
    logger.info("Database initialised at %s", config.DATABASE_PATH)


# ──────────────────────────────────────────────
#  WRITE
# ──────────────────────────────────────────────
def insert_signal(
    signal_id: str,
    pair: str,
    direction: str,
    entry: str,
    sl: str,
    tp1: str,
    tp2: str,
    tp3: str,
) -> bool:
    """Insert a new signal. Returns False if signal_id already exists."""
    now = datetime.now(timezone.utc).isoformat()
    try:
        with _connect() as conn:
            conn.execute(
                """INSERT INTO signals
                   (signal_id, pair, direction, entry, sl, tp1, tp2, tp3, created_utc, sent)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                (signal_id, pair, direction, entry, sl, tp1, tp2, tp3, now),
            )
        logger.info("Signal stored: %s (%s %s)", signal_id, pair, direction)
        return True
    except sqlite3.IntegrityError:
        logger.warning("Duplicate signal_id rejected: %s", signal_id)
        return False


def mark_sent(signal_id: str) -> None:
    """Mark a signal as sent to Telegram."""
    with _connect() as conn:
        conn.execute(
            "UPDATE signals SET sent = 1 WHERE signal_id = ?", (signal_id,)
        )


# ──────────────────────────────────────────────
#  READ / QUERY
# ──────────────────────────────────────────────
def signal_exists(signal_id: str) -> bool:
    """Check whether a signal_id is already stored."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM signals WHERE signal_id = ?", (signal_id,)
        ).fetchone()
    return row is not None


def get_signals_today() -> int:
    """Return count of signals created today (UTC)."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with _connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM signals WHERE created_utc LIKE ?",
            (f"{today}%",),
        ).fetchone()
    return row["cnt"] if row else 0


def last_signal_time_for_pair(pair: str) -> Optional[datetime]:
    """Return the UTC datetime of the most recent signal for *pair*."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT created_utc FROM signals WHERE pair = ? ORDER BY created_utc DESC LIMIT 1",
            (pair,),
        ).fetchone()
    if row:
        return datetime.fromisoformat(row["created_utc"])
    return None


def recent_signal_exists(pair: str, direction: str, entry: str, window_minutes: int) -> bool:
    """Return True if the same pair+direction+entry was stored within *window_minutes*."""
    cutoff = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        rows = conn.execute(
            """SELECT created_utc FROM signals
               WHERE pair = ? AND direction = ? AND entry = ?
               ORDER BY created_utc DESC LIMIT 1""",
            (pair, direction, entry),
        ).fetchone()
    if not rows:
        return False
    stored = datetime.fromisoformat(rows["created_utc"])
    diff = (datetime.now(timezone.utc) - stored).total_seconds() / 60
    return diff < window_minutes

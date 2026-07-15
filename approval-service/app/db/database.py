import aiosqlite
from pathlib import Path

from app.core.config import settings

# Парсим путь из database_url: sqlite+aiosqlite:///./approval.db → ./approval.db
_DB_PATH = settings.database_url.replace("sqlite+aiosqlite:///", "")


async def get_db() -> aiosqlite.Connection:
    """Return a connection with Row factory and WAL mode."""
    db = await aiosqlite.connect(_DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db():
    """Create tables if they don't exist."""
    db = await get_db()
    try:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS approval_requests (
                id              TEXT PRIMARY KEY,
                workspace_id    TEXT NOT NULL,
                source_type     TEXT NOT NULL,
                source_id       TEXT NOT NULL,
                title           TEXT NOT NULL,
                description     TEXT,
                status          TEXT NOT NULL DEFAULT 'pending',
                created_by      TEXT NOT NULL,
                created_at      TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at      TEXT NOT NULL DEFAULT (datetime('now')),
                reviewer_user_ids TEXT NOT NULL DEFAULT '[]'
            );

            CREATE INDEX IF NOT EXISTS idx_requests_workspace
                ON approval_requests(workspace_id);
            CREATE INDEX IF NOT EXISTS idx_requests_ws_status
                ON approval_requests(workspace_id, status);

            CREATE TABLE IF NOT EXISTS approval_events (
                id              TEXT PRIMARY KEY,
                request_id      TEXT NOT NULL REFERENCES approval_requests(id) ON DELETE CASCADE,
                action          TEXT NOT NULL,
                actor_user_id   TEXT NOT NULL,
                comment         TEXT,
                old_status      TEXT,
                new_status      TEXT NOT NULL,
                created_at      TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_events_request
                ON approval_events(request_id);
        """)
        await db.commit()
    finally:
        await db.close()

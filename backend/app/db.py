"""SQLite access. One short-lived autocommit connection per operation."""
import sqlite3
from contextlib import closing

from .config import db_path

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'approved',
        token_version INTEGER NOT NULL DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS qa_pairs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
        question TEXT NOT NULL,
        answer TEXT NOT NULL,
        category TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """,
)


def connect() -> sqlite3.Connection:
    # mode=rw: never create an empty database by accident
    conn = sqlite3.connect(f"{db_path().resolve().as_uri()}?mode=rw", uri=True, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def fetch_one(sql: str, params: tuple = ()) -> dict | None:
    with closing(connect()) as conn:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None


def fetch_all(sql: str, params: tuple = ()) -> list[dict]:
    with closing(connect()) as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def execute(sql: str, params: tuple = ()) -> tuple[int, int]:
    """Run one statement and return (last inserted id, changed row count)."""
    with closing(connect()) as conn:
        cursor = conn.execute(sql, params)
        return cursor.lastrowid, cursor.rowcount


def init_db(create: bool = False) -> None:
    """Create missing tables and columns. Refuses a missing database unless `create`."""
    path = db_path()
    if not path.is_file():
        if not create:
            raise RuntimeError(
                f"Database not found: {path}. For a brand new install run: "
                "scripts/system.sh --init-db"
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        sqlite3.connect(path).close()

    with closing(connect()) as conn:
        for statement in SCHEMA:
            conn.execute(statement)

        def columns(table: str) -> set[str]:
            return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}

        # Accounts that predate the approval wall stay approved
        users = columns("users")
        if "status" not in users:
            conn.execute("ALTER TABLE users ADD COLUMN status TEXT NOT NULL DEFAULT 'approved'")
        if "token_version" not in users:
            conn.execute("ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0")
        if "category" not in columns("qa_pairs"):
            conn.execute("ALTER TABLE qa_pairs ADD COLUMN category TEXT")


if __name__ == "__main__":
    init_db(create=True)
    print(f"Database ready: {db_path()}")

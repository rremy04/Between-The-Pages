"""SQLite connection handling and schema.

The schema is created on startup, so there is no separate migration step for
this prototype. Lists are stored as JSON text columns.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS beverages (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    category     TEXT NOT NULL,
    temperature  TEXT NOT NULL,
    sweetness    INTEGER NOT NULL CHECK (sweetness BETWEEN 1 AND 5),
    intensity    INTEGER NOT NULL CHECK (intensity BETWEEN 1 AND 5),
    flavors      TEXT NOT NULL,
    ingredients  TEXT NOT NULL,
    moods        TEXT NOT NULL,
    description  TEXT NOT NULL,
    seasonal     INTEGER NOT NULL DEFAULT 0,
    verified     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS cache (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS shares (
    id          TEXT PRIMARY KEY,
    volume_id   TEXT NOT NULL,
    book_title  TEXT NOT NULL,
    beverage_id TEXT NOT NULL REFERENCES beverages(id),
    note        TEXT NOT NULL DEFAULT '',
    created_at  REAL NOT NULL
);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

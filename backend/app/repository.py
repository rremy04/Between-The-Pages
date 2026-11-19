"""All SQL lives here. Routes and services never write queries directly."""

import json
import time
import uuid
from pathlib import Path
from typing import Any

from .db import Database

BEVERAGE_COLUMNS = (
    "id", "name", "category", "temperature", "sweetness", "intensity",
    "flavors", "ingredients", "moods", "description", "seasonal", "verified",
)
JSON_COLUMNS = {"flavors", "ingredients", "moods"}


def _beverage_from_row(row: Any) -> dict:
    data = {col: row[col] for col in BEVERAGE_COLUMNS}
    for col in JSON_COLUMNS:
        data[col] = json.loads(data[col])
    data["seasonal"] = bool(data["seasonal"])
    data["verified"] = bool(data["verified"])
    return data


def seed_beverages(db: Database, path: Path) -> None:
    """Load the hand-curated menu from JSON. The JSON file is the source of truth."""
    items = json.loads(path.read_text(encoding="utf-8"))
    placeholders = ", ".join("?" for _ in BEVERAGE_COLUMNS)
    updates = ", ".join(f"{c} = excluded.{c}" for c in BEVERAGE_COLUMNS if c != "id")
    rows = []
    for item in items:
        rows.append((
            item["id"], item["name"], item["category"], item["temperature"],
            item["sweetness"], item["intensity"],
            json.dumps(item["flavors"]), json.dumps(item["ingredients"]),
            json.dumps(item["moods"]), item["description"],
            int(item.get("seasonal", False)), int(item.get("verified", False)),
        ))
    with db.connect() as conn:
        conn.executemany(
            f"INSERT INTO beverages ({', '.join(BEVERAGE_COLUMNS)}) VALUES ({placeholders}) "
            f"ON CONFLICT(id) DO UPDATE SET {updates}",
            rows,
        )


def list_beverages(db: Database) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM beverages ORDER BY name").fetchall()
    return [_beverage_from_row(r) for r in rows]


def get_beverage(db: Database, beverage_id: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM beverages WHERE id = ?", (beverage_id,)).fetchone()
    return _beverage_from_row(row) if row else None


def cache_get(db: Database, key: str, ttl_seconds: int) -> Any | None:
    with db.connect() as conn:
        row = conn.execute("SELECT value, created_at FROM cache WHERE key = ?", (key,)).fetchone()
    if row is None or time.time() - row["created_at"] > ttl_seconds:
        return None
    return json.loads(row["value"])


def cache_set(db: Database, key: str, value: Any) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO cache (key, value, created_at) VALUES (?, ?, ?)",
            (key, json.dumps(value), time.time()),
        )


def create_share(db: Database, volume_id: str, book_title: str,
                 beverage_id: str, note: str) -> str:
    share_id = uuid.uuid4().hex
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO shares (id, volume_id, book_title, beverage_id, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (share_id, volume_id, book_title, beverage_id, note, time.time()),
        )
    return share_id


def get_share(db: Database, share_id: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT s.id, s.volume_id, s.book_title, s.note, s.created_at, s.beverage_id "
            "FROM shares s WHERE s.id = ?",
            (share_id,),
        ).fetchone()
        if row is None:
            return None
        beverage = conn.execute("SELECT * FROM beverages WHERE id = ?", (row["beverage_id"],)).fetchone()
    return {
        "id": row["id"],
        "volume_id": row["volume_id"],
        "book_title": row["book_title"],
        "note": row["note"],
        "created_at": row["created_at"],
        "beverage": _beverage_from_row(beverage),
    }

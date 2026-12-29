from contextlib import contextmanager
import json
import os
import sqlite3
from datetime import datetime, timezone


DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DB_PATH = os.path.join(DB_DIR, "history.db")


@contextmanager
def _connect():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id TEXT,
                source_type TEXT NOT NULL,
                title TEXT NOT NULL,
                author TEXT,
                thumbnail_url TEXT,
                url TEXT,
                mode TEXT NOT NULL,
                length TEXT NOT NULL,
                language TEXT NOT NULL,
                engine_used TEXT NOT NULL,
                duration_formatted TEXT,
                compression_ratio REAL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_entry(payload: dict) -> int:
    meta = payload.get("metadata", {})
    stats = payload.get("stats", {})
    created_at = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO summaries (
                video_id, source_type, title, author, thumbnail_url, url,
                mode, length, language, engine_used, duration_formatted,
                compression_ratio, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                meta.get("video_id"),
                payload.get("source_type", "youtube"),
                meta.get("title") or "Untitled Podcast",
                meta.get("author") or "",
                meta.get("thumbnail_url"),
                meta.get("url"),
                payload.get("mode", "executive"),
                payload.get("length", "medium"),
                payload.get("language", "English"),
                payload.get("engine_used", "local-extractive"),
                stats.get("duration_formatted", "00:00"),
                float(stats.get("compression_ratio", 0.0)),
                json.dumps(payload),
                created_at,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def list_entries(limit: int = 30) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, video_id, source_type, title, author, thumbnail_url, url,
                   mode, length, language, engine_used, duration_formatted,
                   compression_ratio, created_at
            FROM summaries
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_entry(entry_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT id, result_json, created_at FROM summaries WHERE id = ?",
            (entry_id,),
        ).fetchone()
    if not row:
        return None
    data = json.loads(row["result_json"])
    data["history_id"] = row["id"]
    data["created_at"] = row["created_at"]
    return data


def delete_entry(entry_id: int) -> bool:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM summaries WHERE id = ?", (entry_id,))
        conn.commit()
        return cur.rowcount > 0


def clear_all() -> int:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM summaries")
        conn.commit()
        return cur.rowcount

"""
SQLite storage for StudyPulse AI study history sessions.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "studypulse.db"


def get_db_path() -> Path:
    env_path = os.environ.get("STUDYPULSE_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def _connect() -> sqlite3.Connection:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS study_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                word_count INTEGER NOT NULL,
                notes_preview TEXT NOT NULL,
                full_text TEXT NOT NULL,
                result_json TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_session(title: str, full_text: str, result: Dict[str, object]) -> int:
    init_db()
    clean_title = (title or "").strip() or full_text.strip().splitlines()[0][:60]
    if len(clean_title) > 60:
        clean_title = clean_title[:57] + "..."
    preview = full_text.strip()[:140]
    word_count = len(full_text.split())
    created_at = datetime.now(timezone.utc).isoformat()

    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO study_sessions (title, created_at, word_count, notes_preview, full_text, result_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (clean_title, created_at, word_count, preview, full_text, json.dumps(result)),
        )
        conn.commit()
        return int(cur.lastrowid)


def list_sessions(limit: int = 25) -> List[Dict[str, object]]:
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, title, created_at, word_count, notes_preview
            FROM study_sessions
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_session(session_id: int) -> Optional[Dict[str, object]]:
    init_db()
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT id, title, created_at, word_count, notes_preview, full_text, result_json
            FROM study_sessions
            WHERE id = ?
            """,
            (session_id,),
        ).fetchone()
    if not row:
        return None
    data = dict(row)
    data["result"] = json.loads(data.pop("result_json"))
    return data


def delete_session(session_id: int) -> bool:
    init_db()
    with _connect() as conn:
        cur = conn.execute("DELETE FROM study_sessions WHERE id = ?", (session_id,))
        conn.commit()
        return cur.rowcount > 0

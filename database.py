"""SQLite save and load for the mood log (data/mood.db). No images are stored."""
from __future__ import annotations

import sqlite3
from datetime import datetime

import pandas as pd

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at DATETIME NOT NULL,
    ended_at DATETIME,
    note TEXT,
    dominant_emotion TEXT
);
CREATE TABLE IF NOT EXISTS mood_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    time DATETIME NOT NULL,
    emotion TEXT NOT NULL,
    confidence REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_entries_session ON mood_entries(session_id);
"""


def _now() -> str:
    return datetime.now().strftime(config.DATETIME_FMT)


def connect(db_path=config.DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path=config.DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
    close_orphan_sessions(db_path)


def close_orphan_sessions(db_path=config.DB_PATH) -> None:
    """Sessions left open by a crash or closed browser get closed at their last entry."""
    with connect(db_path) as conn:
        rows = conn.execute("SELECT id, started_at FROM sessions WHERE ended_at IS NULL").fetchall()
    for sid, started in rows:
        last = None
        with connect(db_path) as conn:
            last = conn.execute("SELECT MAX(time) FROM mood_entries WHERE session_id=?", (sid,)).fetchone()[0]
        end_session(sid, ended_at=last or started, db_path=db_path)


def start_session(note: str = "", db_path=config.DB_PATH) -> int:
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO sessions (started_at, note) VALUES (?, ?)", (_now(), note.strip() or None)
        )
        return int(cur.lastrowid)


def add_entry(session_id: int, emotion: str, confidence: float, db_path=config.DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO mood_entries (session_id, time, emotion, confidence) VALUES (?, ?, ?, ?)",
            (session_id, _now(), emotion, round(float(confidence), 4)),
        )


def dominant_emotion(session_id: int, db_path=config.DB_PATH) -> str | None:
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT emotion FROM mood_entries WHERE session_id=? "
            "GROUP BY emotion ORDER BY COUNT(*) DESC LIMIT 1",
            (session_id,),
        ).fetchone()
    return row[0] if row else None


def end_session(session_id: int, ended_at: str | None = None, db_path=config.DB_PATH) -> None:
    dom = dominant_emotion(session_id, db_path)
    with connect(db_path) as conn:
        conn.execute(
            "UPDATE sessions SET ended_at=?, dominant_emotion=? WHERE id=?",
            (ended_at or _now(), dom, session_id),
        )


def update_note(session_id: int, note: str, db_path=config.DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.execute("UPDATE sessions SET note=? WHERE id=?", (note.strip() or None, session_id))


def delete_session(session_id: int, db_path=config.DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.execute("DELETE FROM mood_entries WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM sessions WHERE id=?", (session_id,))


def load_sessions(db_path=config.DB_PATH) -> pd.DataFrame:
    with connect(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT s.*, COUNT(e.id) AS entries FROM sessions s "
            "LEFT JOIN mood_entries e ON e.session_id = s.id "
            "GROUP BY s.id ORDER BY s.started_at DESC",
            conn,
        )
    for col in ("started_at", "ended_at"):
        df[col] = pd.to_datetime(df[col])
    return df


def load_entries(session_id: int | None = None, db_path=config.DB_PATH) -> pd.DataFrame:
    """All entries (or one session's), joined with the session note."""
    sql = (
        "SELECT e.id, e.session_id, e.time, e.emotion, e.confidence, s.note "
        "FROM mood_entries e JOIN sessions s ON s.id = e.session_id"
    )
    params: tuple = ()
    if session_id is not None:
        sql += " WHERE e.session_id = ?"
        params = (session_id,)
    sql += " ORDER BY e.time"
    with connect(db_path) as conn:
        df = pd.read_sql_query(sql, conn, params=params)
    df["time"] = pd.to_datetime(df["time"])
    return df

"""SQLite storage (Python standard library only - nothing extra to install).

One connection per request (see get_db). JSON fields are stored as TEXT and decoded by row().
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from ..config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, full_name TEXT NOT NULL, role TEXT NOT NULL,
  password_hash TEXT NOT NULL, created_at TEXT NOT NULL, is_demo INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS projects (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, course TEXT, description TEXT, member_code TEXT UNIQUE,
  teacher_code TEXT UNIQUE, created_by INTEGER REFERENCES users(id), start_date TEXT, deadline TEXT,
  settings TEXT DEFAULT '{}', created_at TEXT NOT NULL, is_demo INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS members (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  user_id INTEGER REFERENCES users(id), name TEXT NOT NULL, email TEXT, aliases TEXT DEFAULT '[]',
  skills TEXT DEFAULT '[]', role_in_team TEXT, is_leader INTEGER DEFAULT 0, created_at TEXT NOT NULL,
  UNIQUE(project_id, user_id));
CREATE TABLE IF NOT EXISTS project_teachers (
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id),
  PRIMARY KEY(project_id, user_id));
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  member_id INTEGER REFERENCES members(id) ON DELETE SET NULL, author_name TEXT, text TEXT NOT NULL,
  created_at TEXT NOT NULL, classification TEXT, suggestion TEXT, suggestion_status TEXT DEFAULT 'none');
CREATE INDEX IF NOT EXISTS ix_messages_project ON messages(project_id, id);
CREATE TABLE IF NOT EXISTS milestones (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  title TEXT NOT NULL, description TEXT, due_date TEXT, component_key TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  title TEXT NOT NULL, description TEXT, assignee_id INTEGER REFERENCES members(id) ON DELETE SET NULL,
  created_by INTEGER REFERENCES members(id) ON DELETE SET NULL, status TEXT NOT NULL DEFAULT 'todo',
  due_date TEXT, created_at TEXT NOT NULL, completed_at TEXT, source TEXT DEFAULT 'manual',
  milestone_id INTEGER REFERENCES milestones(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS commits (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  hash TEXT NOT NULL, author TEXT, email TEXT, date TEXT, message TEXT, files TEXT, effort TEXT,
  UNIQUE(project_id, hash));
CREATE TABLE IF NOT EXISTS files (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  member_id INTEGER REFERENCES members(id) ON DELETE SET NULL, filename TEXT NOT NULL, kind TEXT, words INTEGER,
  size INTEGER, uploaded_at TEXT NOT NULL, purpose TEXT DEFAULT 'knowledge', sections INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  file_id INTEGER REFERENCES files(id) ON DELETE CASCADE, source TEXT, text TEXT, is_code INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS submissions (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  milestone_id INTEGER NOT NULL REFERENCES milestones(id) ON DELETE CASCADE,
  file_id INTEGER REFERENCES files(id) ON DELETE SET NULL, member_id INTEGER REFERENCES members(id) ON DELETE SET NULL,
  note TEXT, submitted_at TEXT NOT NULL, status TEXT DEFAULT 'submitted', feedback TEXT, marks REAL,
  reviewed_by INTEGER REFERENCES users(id), reviewed_at TEXT);
CREATE TABLE IF NOT EXISTS viva_sessions (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE, started_by INTEGER REFERENCES users(id),
  mode TEXT NOT NULL, language TEXT DEFAULT 'en', num_questions INTEGER DEFAULT 5, status TEXT DEFAULT 'active',
  created_at TEXT NOT NULL, finished_at TEXT, summary TEXT, ai_note TEXT, teacher_marks REAL, teacher_comment TEXT);
CREATE TABLE IF NOT EXISTS viva_turns (
  id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES viva_sessions(id) ON DELETE CASCADE,
  idx INTEGER NOT NULL, question TEXT NOT NULL, topic TEXT, difficulty TEXT, reference TEXT, source TEXT,
  key_points TEXT DEFAULT '[]', is_followup INTEGER DEFAULT 0, origin TEXT DEFAULT 'builtin', answer TEXT,
  metrics TEXT, evaluation TEXT, teacher_score REAL, asked_at TEXT, answered_at TEXT);
CREATE TABLE IF NOT EXISTS meetings (
  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  title TEXT NOT NULL, held_at TEXT NOT NULL, duration_min INTEGER DEFAULT 30, agenda TEXT, notes TEXT,
  attendees TEXT DEFAULT '[]', minutes TEXT, minutes_at TEXT, created_by INTEGER REFERENCES users(id), created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_meetings_project ON meetings(project_id, held_at);
CREATE TABLE IF NOT EXISTS notification_reads (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, key TEXT NOT NULL, read_at TEXT NOT NULL,
  PRIMARY KEY(user_id, key));
CREATE TABLE IF NOT EXISTS chat_seen (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  last_id INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id, project_id));
CREATE TABLE IF NOT EXISTS analyses (
  project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE, result TEXT, created_at TEXT);
"""

JSON_COLS = {"settings", "aliases", "skills", "classification", "suggestion", "files", "effort", "summary",
             "key_points", "metrics", "evaluation", "result", "attendees", "minutes"}


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(settings.DB_PATH, timeout=15, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init() -> None:
    con = connect()
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(SCHEMA)
        _migrate(con)
        con.commit()
    finally:
        con.close()


# Columns added after the first release: (table, column, type). Added in place on start-up.
MIGRATIONS = [
    ("messages", "voice", "INTEGER DEFAULT 0"),
    ("messages", "audio_path", "TEXT"),
    ("messages", "duration_s", "REAL"),
    ("messages", "transcript_by", "TEXT"),
]


def _migrate(con) -> None:
    for table, col, typ in MIGRATIONS:
        have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        if col not in have:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")


def get_db():
    con = connect()
    try:
        yield con
    finally:
        con.close()


def row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in JSON_COLS & d.keys():
        if isinstance(d[k], str):
            try:
                d[k] = json.loads(d[k])
            except ValueError:
                pass
    return d


def rows(rs) -> list[dict]:
    return [row(r) for r in rs]


def one(con, sql: str, *args) -> dict | None:
    return row(con.execute(sql, args).fetchone())


def many(con, sql: str, *args) -> list[dict]:
    return rows(con.execute(sql, args).fetchall())


def insert(con, table: str, data: dict) -> int:
    data = {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in data.items()}
    cols = ", ".join(data)
    cur = con.execute(f"INSERT INTO {table} ({cols}) VALUES ({', '.join('?' for _ in data)})", tuple(data.values()))
    return cur.lastrowid


def update(con, table: str, id_: int, data: dict, key: str = "id") -> None:
    if not data:
        return
    data = {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in data.items()}
    con.execute(f"UPDATE {table} SET {', '.join(f'{k} = ?' for k in data)} WHERE {key} = ?", (*data.values(), id_))


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")

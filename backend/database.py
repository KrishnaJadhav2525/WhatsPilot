"""
database.py – SQLite storage for notes, tasks, and reminders.

Design decisions:
  • SQLite is built into Python – zero setup, single-file database.
  • We use WAL mode for better concurrent read/write performance.
  • Every table includes a 'phone' column so data is per-user.
  • Timestamps use ISO-8601 strings for human readability in logs.
"""

import os
import sqlite3
from datetime import datetime

from config import DATABASE_PATH, DATA_DIR


def _connect() -> sqlite3.Connection:
    """Open a connection to the SQLite database, creating the data dir and
    tables if they don't exist yet."""
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row          # access columns by name
    conn.execute("PRAGMA journal_mode=WAL") # better concurrency
    return conn


def init_db():
    """Create all tables if they don't exist.  Safe to call on every start."""
    conn = _connect()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            phone       TEXT    NOT NULL,
            content     TEXT    NOT NULL,
            created_at  TEXT    NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            phone       TEXT    NOT NULL,
            content     TEXT    NOT NULL,
            done        INTEGER NOT NULL DEFAULT 0,
            created_at  TEXT    NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            phone       TEXT    NOT NULL,
            message     TEXT    NOT NULL,
            remind_at   TEXT    NOT NULL,
            sent        INTEGER NOT NULL DEFAULT 0,
            created_at  TEXT    NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# ── Notes ─────────────────────────────────────────────────────────────────

def add_note(phone: str, content: str) -> int:
    """Save a note and return its ID."""
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO notes (phone, content, created_at) VALUES (?, ?, ?)",
        (phone, content, datetime.now().isoformat()),
    )
    conn.commit()
    note_id = cursor.lastrowid
    conn.close()
    return note_id


def list_notes(phone: str) -> list[dict]:
    """Return all notes for a phone number, newest first."""
    conn = _connect()
    rows = conn.execute(
        "SELECT id, content, created_at FROM notes WHERE phone = ? ORDER BY id DESC",
        (phone,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_note(phone: str, note_id: int) -> bool:
    """Delete a note by ID.  Returns True if a row was actually deleted."""
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM notes WHERE id = ? AND phone = ?", (note_id, phone))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


# ── Tasks ─────────────────────────────────────────────────────────────────

def add_task(phone: str, content: str) -> int:
    """Add a task and return its ID."""
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO tasks (phone, content, created_at) VALUES (?, ?, ?)",
        (phone, content, datetime.now().isoformat()),
    )
    conn.commit()
    task_id = cursor.lastrowid
    conn.close()
    return task_id


def list_tasks(phone: str) -> list[dict]:
    """Return all incomplete tasks for a phone number."""
    conn = _connect()
    rows = conn.execute(
        "SELECT id, content, done, created_at FROM tasks WHERE phone = ? ORDER BY id",
        (phone,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def complete_task(phone: str, task_id: int) -> bool:
    """Mark a task as done.  Returns True if a row was updated."""
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE tasks SET done = 1 WHERE id = ? AND phone = ?",
        (task_id, phone),
    )
    conn.commit()
    updated = cursor.rowcount > 0
    conn.close()
    return updated


# ── Reminders ─────────────────────────────────────────────────────────────

def add_reminder(phone: str, message: str, remind_at: str) -> int:
    """Schedule a reminder.  `remind_at` should be ISO-8601."""
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO reminders (phone, message, remind_at, created_at) VALUES (?, ?, ?, ?)",
        (phone, message, remind_at, datetime.now().isoformat()),
    )
    conn.commit()
    reminder_id = cursor.lastrowid
    conn.close()
    return reminder_id


def get_due_reminders() -> list[dict]:
    """Return all unsent reminders whose time has passed."""
    conn = _connect()
    now = datetime.now().isoformat()
    rows = conn.execute(
        "SELECT id, phone, message, remind_at FROM reminders WHERE sent = 0 AND remind_at <= ?",
        (now,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_reminder_sent(reminder_id: int):
    """Flag a reminder as sent so it isn't re-delivered."""
    conn = _connect()
    conn.execute("UPDATE reminders SET sent = 1 WHERE id = ?", (reminder_id,))
    conn.commit()
    conn.close()

"""SQLite persistence layer for task history."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

# Default DB path can be overridden via environment variable
_DEFAULT_DB_PATH = os.environ.get("AGENT_DB_PATH", "tasks.db")


class TaskDatabase:

    def __init__(self, db_path: str = _DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        self._ensure_table()


    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_table(self) -> None:
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    task        TEXT    NOT NULL,
                    final_output TEXT,
                    success     BOOLEAN NOT NULL DEFAULT 0,
                    tools_used  TEXT    NOT NULL DEFAULT '[]',
                    steps       TEXT    NOT NULL DEFAULT '[]',
                    error       TEXT,
                    timestamp   TEXT    NOT NULL
                )
            """)
            conn.commit()

    # CRUD

    def save_task(self, data: dict[str, Any]) -> int:
        """Insert a completed task and return its row id."""
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (task, final_output, success, tools_used, steps, error, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["task"],
                    json.dumps(data["final_output"]),
                    data["success"],
                    json.dumps(data["tools_used"]),
                    json.dumps(data["steps"]),
                    data.get("error"),
                    data["timestamp"],
                ),
            )
            conn.commit()
            return cursor.lastrowid  # type: ignore[return-value]

    def get_task(self, task_id: int) -> dict[str, Any] | None:
        """Retrieve a single task by id."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return self._row_to_dict(row) if row else None

    def get_history(self, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        """Return recent tasks, newest first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def delete_task(self, task_id: int) -> bool:
        """Delete a task by id. Returns True if a row was deleted."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            conn.commit()
            return cursor.rowcount > 0

    def clear_all(self) -> int:
        """Delete all tasks. Returns number of rows removed."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM tasks")
            conn.commit()
            return cursor.rowcount

    # Helpers

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["final_output"] = json.loads(d["final_output"]) if d["final_output"] else None
        d["tools_used"] = json.loads(d["tools_used"])
        d["steps"] = json.loads(d["steps"])
        d["success"] = bool(d["success"])
        return d

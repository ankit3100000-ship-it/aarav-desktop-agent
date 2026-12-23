"""SQLite storage for approved memories. Every query is limited to one profile."""

import sqlite3
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS memories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    category   TEXT NOT NULL,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (profile_id, content)
);
"""


@dataclass(frozen=True)
class Memory:
    id: int
    category: str
    content: str
    created_at: str
    updated_at: str


class MemoryDatabase:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.execute("PRAGMA secure_delete = ON")  # overwrite deleted text with zeros
        self._db.executescript(SCHEMA)

    def close(self) -> None:
        self._db.close()

    def profile_id(self, name: str) -> int:
        """Find a profile, creating it when new."""
        with self._db:
            self._db.execute("INSERT OR IGNORE INTO profiles (name) VALUES (?)", (name,))
        return self._db.execute("SELECT id FROM profiles WHERE name = ?", (name,)).fetchone()[0]

    def add(self, profile_id: int, category: str, content: str) -> bool:
        """Save a memory. Returns False if the same text is already saved."""
        with self._db:
            cursor = self._db.execute(
                "INSERT OR IGNORE INTO memories (profile_id, category, content) VALUES (?, ?, ?)",
                (profile_id, category, content),
            )
        return cursor.rowcount == 1

    def list(self, profile_id: int) -> list[Memory]:
        """All memories of one profile, newest change first."""
        rows = self._db.execute(
            "SELECT id, category, content, created_at, updated_at FROM memories "
            "WHERE profile_id = ? ORDER BY updated_at DESC, id DESC",
            (profile_id,),
        )
        return [Memory(*row) for row in rows]

    def update(self, profile_id: int, memory_id: int, content: str) -> bool:
        with self._db:
            cursor = self._db.execute(
                "UPDATE OR IGNORE memories SET content = ?, updated_at = datetime('now') "
                "WHERE id = ? AND profile_id = ?",
                (content, memory_id, profile_id),
            )
        return cursor.rowcount == 1

    def delete(self, profile_id: int, memory_id: int) -> bool:
        with self._db:
            cursor = self._db.execute(
                "DELETE FROM memories WHERE id = ? AND profile_id = ?", (memory_id, profile_id)
            )
        return cursor.rowcount == 1

    def delete_all(self, profile_id: int) -> int:
        with self._db:
            cursor = self._db.execute("DELETE FROM memories WHERE profile_id = ?", (profile_id,))
        return cursor.rowcount

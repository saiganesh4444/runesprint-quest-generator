"""Thread-safe in-memory storage for generated quests.

The brief asks for a simple in-memory list with "the last 4 generated
quests" retrievable. This module is that list, with a lock (the HTTP
server is threaded) and small records so the API can also return ids and
timestamps without changing the documented ``/last-quests`` shape.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

__all__ = ["QuestStore"]


class QuestStore:
    """Append-only in-memory store of generated quest records."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[dict[str, Any]] = []
        self._next_id = 1

    def add(self, theme: str, difficulty: int, quest: str) -> dict[str, Any]:
        """Store a generated quest and return a copy of its record."""
        with self._lock:
            record = {
                "id": self._next_id,
                "theme": theme,
                "difficulty": difficulty,
                "challenge_rating": difficulty,
                "quest": quest,
                "description": quest,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            self._next_id += 1
            self._records.append(record)
            return dict(record)

    def last(self, n: int = 4) -> list[str]:
        """Return the last ``n`` quest descriptions, oldest to newest."""
        if n <= 0:
            return []
        with self._lock:
            return [record["quest"] for record in self._records[-n:]]

    def last_records(self, n: int = 4) -> list[dict[str, Any]]:
        """Return full records for the last ``n`` quests (copies)."""
        if n <= 0:
            return []
        with self._lock:
            return [dict(record) for record in self._records[-n:]]

    def all_descriptions(self) -> list[str]:
        with self._lock:
            return [record["quest"] for record in self._records]

    def clear(self) -> None:
        with self._lock:
            self._records.clear()
            self._next_id = 1

    def __len__(self) -> int:
        with self._lock:
            return len(self._records)

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

from ..core.models import Track
from ..errors import StorageError

SCHEMA = """
CREATE TABLE IF NOT EXISTS downloads (
    provider    TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    title       TEXT,
    artist      TEXT,
    path        TEXT,
    status      TEXT NOT NULL,
    error       TEXT,
    created_at  REAL NOT NULL,
    PRIMARY KEY (provider, provider_id)
);
CREATE INDEX IF NOT EXISTS idx_downloads_created ON downloads(created_at);
"""


class History:


    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._lock = threading.Lock()
            self._conn = sqlite3.connect(self.path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            with self._lock:
                self._conn.executescript(SCHEMA)
                self._conn.commit()
        except (OSError, sqlite3.Error) as exc:
            raise StorageError(
                "Не удалось открыть историю загрузок", detail=exc
            ) from exc

    def get(self, track: Track) -> sqlite3.Row | None:
        with self._lock:
            cursor = self._conn.execute(
                "SELECT * FROM downloads WHERE provider = ? AND provider_id = ?",
                (track.provider, track.provider_id),
            )
            return cursor.fetchone()

    def is_done(self, track: Track) -> bool:
        row = self.get(track)
        return bool(
            row
            and row["status"] == "done"
            and row["path"]
            and Path(row["path"]).exists()
        )

    def mark(
        self,
        track: Track,
        status: str,
        path: Path | None = None,
        error: str | None = None,
    ) -> None:
        try:
            with self._lock:
                self._conn.execute(
                    """
                    INSERT INTO downloads
                        (provider, provider_id, title, artist, path, status, error, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(provider, provider_id) DO UPDATE SET
                        title = excluded.title,
                        artist = excluded.artist,
                        path = COALESCE(excluded.path, downloads.path),
                        status = excluded.status,
                        error = excluded.error,
                        created_at = excluded.created_at
                    """,
                    (
                        track.provider,
                        track.provider_id,
                        track.title,
                        track.artist,
                        str(path) if path else None,
                        status,
                        error,
                        time.time(),
                    ),
                )
                self._conn.commit()
        except sqlite3.Error as exc:
            raise StorageError(
                "Не удалось записать историю загрузки", detail=exc
            ) from exc

    def recent(self, limit: int = 20) -> list[sqlite3.Row]:
        with self._lock:
            cursor = self._conn.execute(
                "SELECT * FROM downloads ORDER BY created_at DESC LIMIT ?", (limit,)
            )
            return list(cursor.fetchall())

    def stats(self) -> dict[str, int]:
        with self._lock:
            cursor = self._conn.execute(
                "SELECT status, COUNT(*) AS count FROM downloads GROUP BY status"
            )
            return {row["status"]: row["count"] for row in cursor.fetchall()}

    def close(self) -> None:
        with self._lock:
            self._conn.close()

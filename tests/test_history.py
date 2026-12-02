from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from muza.core.models import Track
from muza.storage.db import History


class HistoryTests(unittest.TestCase):
    def test_failed_retry_keeps_previous_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = History(Path(tmp) / "history.db")
            try:
                track = Track(
                    provider="demo",
                    provider_id="one",
                    title="One",
                    artists=["Artist"],
                )
                path = Path(tmp) / "One.mp3"
                path.write_bytes(b"data")
                history.mark(track, "done", path)
                history.mark(track, "failed", error="network down")
                row = history.get(track)
                self.assertIsNotNone(row)
                self.assertEqual(row["path"], str(path))
                self.assertEqual(row["status"], "failed")
            finally:
                history.close()


if __name__ == "__main__":
    unittest.main()

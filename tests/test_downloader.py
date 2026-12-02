from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from muza.config import Settings
from muza.core.models import DownloadResult, Track
from muza.downloader import Downloader
from muza.storage.db import History


class FakeDownloader(Downloader):
    def __init__(self, settings: Settings, history: History) -> None:
        super().__init__(settings, history)
        self.calls: list[str] = []

    def _attempt(self, track, root, force, on_progress=None):
        self.calls.append(track.key)
        return DownloadResult(track, "saved", root / "track.mp3")


class DownloaderTests(unittest.TestCase):
    def test_duplicate_tracks_download_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            settings = Settings(
                music_dir=home / "music",
                template="{title}",
                workers=2,
                retries=1,
                timeout=5,
                db_path=home / "history.db",
            )
            history = History(settings.db_path)
            try:
                track = Track(
                    provider="demo",
                    provider_id="one",
                    title="One",
                    artists=["Artist"],
                    stream_url="https://example.com/track.mp3",
                )
                downloader = FakeDownloader(settings, history)
                results = downloader.download([track, track])
                self.assertEqual(downloader.calls, ["demo:one"])
                self.assertEqual(len(results), 2)
                self.assertTrue(all(item.status == "saved" for item in results))
            finally:
                history.close()


if __name__ == "__main__":
    unittest.main()

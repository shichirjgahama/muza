from __future__ import annotations

import unittest
from unittest.mock import patch

from muza.config import Settings
from muza.providers import youtube

ENTRY = {
    "id": "dQw4w9WgXcQ",
    "title": "Song",
    "channel": "Artist",
    "duration": 200,
    "thumbnails": [{"url": "https://i.example/1.jpg"}],
    "formats": [
        {"url": "https://video.example", "vcodec": "h264", "abr": 320},
        {"url": "https://audio-low.example", "vcodec": "none", "abr": 64},
        {"url": "https://audio-hi.example", "vcodec": "none", "abr": 160},
    ],
}


class HelpersTests(unittest.TestCase):
    def test_audio_url_picks_best_audio(self):
        self.assertEqual(youtube.YouTubeProvider._audio_url(ENTRY), "https://audio-hi.example")

    def test_audio_url_without_formats(self):
        self.assertEqual(
            youtube.YouTubeProvider._audio_url({"url": "https://single.example"}),
            "https://single.example",
        )

    def test_thumbnail(self):
        self.assertEqual(youtube._thumbnail(ENTRY), "https://i.example/1.jpg")
        self.assertIsNone(youtube._thumbnail({}))


class AvailabilityTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict("os.environ", {"MUZA_YOUTUBE_ENABLED": ""}):
            ok, reason = youtube.YouTubeProvider.is_available(Settings())
        self.assertFalse(ok)
        self.assertIn("MUZA_YOUTUBE_ENABLED", reason)

    def test_enabled_without_ytdlp(self):
        with patch.dict("os.environ", {"MUZA_YOUTUBE_ENABLED": "1"}), patch.object(
            youtube, "yt_dlp", None
        ):
            ok, reason = youtube.YouTubeProvider.is_available(Settings())
        self.assertFalse(ok)
        self.assertIn("yt-dlp", reason)


class FakeYdl:
    def __init__(self, options):
        self.options = options

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def extract_info(self, query, download=False):
        self.query = query
        return {"entries": [ENTRY]}


class SearchTests(unittest.TestCase):
    def test_search_maps_entry_to_track(self):
        provider = youtube.YouTubeProvider(Settings())
        fake = FakeYdl({})
        with patch.object(youtube, "yt_dlp") as module, patch.dict(
            "os.environ", {"MUZA_YOUTUBE_ENABLED": "1"}, clear=True
        ):
            module.YoutubeDL.return_value = fake
            tracks = provider.search("jazz", limit=5)

        self.assertEqual(len(tracks), 1)
        track = tracks[0]
        self.assertEqual(track.provider, "youtube")
        self.assertEqual(track.provider_id, "dQw4w9WgXcQ")
        self.assertEqual(track.stream_url, "https://audio-hi.example")
        self.assertEqual(track.artist, "Artist")
        self.assertEqual(track.duration, 200)
        self.assertEqual(track.page_url, "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        self.assertIn("ytsearch5:jazz", fake.query)


if __name__ == "__main__":
    unittest.main()

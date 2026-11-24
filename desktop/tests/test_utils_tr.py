from __future__ import annotations

import unittest

from core.utils import tr


class TrackConversionTests(unittest.TestCase):
    def test_player_dict_passes_through(self):
        item = {
            "id": "mz000001",
            "title": "Song",
            "artist": "[vk] Band",
            "cover": "https://img.example/1.jpg",
            "duration": 100,
        }
        self.assertEqual(tr(item), item)

    def test_raw_deezer_track_becomes_player_dict(self):
        raw = {
            "id": 123,
            "title": "Song",
            "artist": {"name": "Band", "id": 7},
            "album": {"title": "Album", "cover_medium": "https://img.example/1.jpg"},
            "duration": 100,
            "preview": "https://audio.example/preview.mp3",
        }
        result = tr(raw)
        self.assertEqual(result["id"], "dz123")
        self.assertEqual(result["artist"], "Band")
        self.assertEqual(result["cover"], "https://img.example/1.jpg")


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import unittest
from pathlib import Path

from muza.audio.paths import build_path, sanitize
from muza.cli import _parse_selection
from muza.core.models import Track


class SanitizeTests(unittest.TestCase):
    def test_replaces_forbidden_characters(self):
        self.assertEqual(sanitize('AC/DC: "Back" <in> Black?'), "AC_DC_ _Back_ _in_ Black_")

    def test_strips_trailing_dots_and_spaces(self):
        self.assertEqual(sanitize("Track name. "), "Track name")

    def test_reserved_windows_name(self):
        self.assertTrue(sanitize("CON").startswith("_"))
        self.assertTrue(sanitize("com1").startswith("_"))

    def test_empty_becomes_unknown(self):
        self.assertEqual(sanitize("   "), "Unknown")
        self.assertEqual(sanitize("..."), "Unknown")

    def test_truncates_long_names(self):
        self.assertLessEqual(len(sanitize("x" * 500)), 80)


class BuildPathTests(unittest.TestCase):
    def setUp(self):
        self.root = Path("D:/Music")
        self.track = Track(
            provider="test",
            provider_id="1",
            title="Song",
            artists=["Artist"],
            album="Album",
            track_number=3,
        )

    def test_default_template(self):
        path = build_path(self.root, self.track, "{artist}/{album}/{track:02d} - {title}", "mp3")
        self.assertEqual(path, self.root / "Artist" / "Album" / "03 - Song.mp3")

    def test_number_dropped_when_unknown(self):
        self.track.track_number = None
        path = build_path(self.root, self.track, "{artist}/{album}/{track:02d} - {title}", "mp3")
        self.assertEqual(path, self.root / "Artist" / "Album" / "Song.mp3")

    def test_extension_is_added_once(self):
        path = build_path(self.root, self.track, "{title}.mp3", "mp3")
        self.assertEqual(path.name, "Song.mp3")

    def test_unknown_placeholder_is_dropped(self):
        path = build_path(self.root, self.track, "{artist}/{nonsense}/{title}", "flac")
        self.assertEqual(path, self.root / "Artist" / "Song.flac")

    def test_missing_album_falls_back(self):
        self.track.album = None
        path = build_path(self.root, self.track, "{artist}/{album}/{title}", "ogg")
        self.assertEqual(path.parent.name, "Singles")


class TrackTests(unittest.TestCase):
    def test_key_and_artist(self):
        track = Track(provider="deezer", provider_id="42", title="X", artists=["A", "B"])
        self.assertEqual(track.key, "deezer:42")
        self.assertEqual(track.artist, "A, B")

    def test_unknown_artist(self):
        track = Track(provider="p", provider_id="1", title="X")
        self.assertEqual(track.artist, "Unknown artist")

    def test_duration_format(self):
        track = Track(provider="p", provider_id="1", title="X", duration=125)
        self.assertEqual(track.duration_str, "2:05")
        self.assertEqual(Track(provider="p", provider_id="2", title="Y").duration_str, "--:--")


class SelectionTests(unittest.TestCase):
    def test_all(self):
        self.assertEqual(_parse_selection("all", 3), [0, 1, 2])

    def test_numbers_and_ranges(self):
        self.assertEqual(_parse_selection("1,3-4", 5), [0, 2, 3])

    def test_ignores_out_of_range(self):
        self.assertEqual(_parse_selection("0,9,2", 3), [1])

    def test_empty_means_cancel(self):
        self.assertEqual(_parse_selection("  ", 3), [])

    def test_garbage_ignored(self):
        self.assertEqual(_parse_selection("abc,-,", 3), [])


if __name__ == "__main__":
    unittest.main()

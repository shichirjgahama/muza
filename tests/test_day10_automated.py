from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from muza.audio.mp4 import set_duration
from muza.audio.paths import build_path, sanitize
from muza.core.models import Track
from muza.errors import ValidationError
from muza.storage.db import History
from muza.validation import require_int, validate_search
from muza.vk_links import parse


def make_track(**overrides) -> Track:
    values = {
        "provider": "demo",
        "provider_id": "track-1",
        "title": "Song",
        "artists": ["Artist"],
        "album": "Album",
        "track_number": 3,
        "duration": 125,
    }
    values.update(overrides)
    return Track(**values)


class RequireIntTests(unittest.TestCase):
    def test_accepts_minimum(self):
        self.assertEqual(require_int(1, "Лимит", minimum=1, maximum=500), 1)

    def test_accepts_maximum(self):
        self.assertEqual(require_int(500, "Лимит", minimum=1, maximum=500), 500)

    def test_rejects_zero(self):
        with self.assertRaises(ValidationError):
            require_int(0, "Лимит", minimum=1, maximum=500)

    def test_rejects_above_maximum(self):
        with self.assertRaises(ValidationError):
            require_int(501, "Лимит", minimum=1, maximum=500)

    def test_rejects_text(self):
        with self.assertRaises(ValidationError):
            require_int("5", "Лимит", minimum=1, maximum=500)

    def test_rejects_bool(self):
        with self.assertRaises(ValidationError):
            require_int(True, "Лимит", minimum=1, maximum=500)


class ValidateSearchTests(unittest.TestCase):
    def test_accepts_valid_query(self):
        self.assertEqual(validate_search("lofi", 10), ("lofi", 10))

    def test_strips_spaces(self):
        self.assertEqual(validate_search("  lofi  ", 5), ("lofi", 5))

    def test_rejects_empty_query(self):
        with self.assertRaises(ValidationError):
            validate_search("   ", 10)

    def test_rejects_too_long_query(self):
        with self.assertRaises(ValidationError):
            validate_search("x" * 201, 10)

    def test_rejects_zero_limit(self):
        with self.assertRaises(ValidationError):
            validate_search("lofi", 0)


class SanitizeTests(unittest.TestCase):
    def test_replaces_forbidden_characters(self):
        self.assertEqual(sanitize("AC/DC: Live?"), "AC_DC_ Live_")

    def test_empty_becomes_unknown(self):
        self.assertEqual(sanitize("   "), "Unknown")

    def test_reserved_name_is_prefixed(self):
        self.assertEqual(sanitize("CON"), "_CON")
        self.assertEqual(sanitize("con.txt"), "_con.txt")

    def test_truncates_long_name(self):
        self.assertEqual(sanitize("x" * 100, max_length=10), "x" * 10)


class BuildPathTests(unittest.TestCase):
    def test_builds_nested_path(self):
        root = Path("music")
        path = build_path(
            root, make_track(), "{artist}/{album}/{track:02d} - {title}", "mp3"
        )
        self.assertEqual(
            path, root / "Artist" / "Album" / "03 - Song.mp3"
        )

    def test_removes_track_placeholder_without_number(self):
        track = make_track(track_number=None)
        path = build_path(Path("music"), track, "{track:02d} - {title}", "mp3")
        self.assertEqual(path, Path("music") / "Song.mp3")

    def test_appends_extension(self):
        path = build_path(Path("music"), make_track(), "{title}", "m4a")
        self.assertEqual(path.name, "Song.m4a")

    def test_falls_back_on_broken_template(self):
        path = build_path(Path("music"), make_track(), "{artist}/{title", "mp3")
        self.assertEqual(
            path, Path("music") / "Artist" / "Album" / "03 - Song.mp3"
        )


def box(name: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload) + 8) + name + payload


def timed_payload(timescale: int, duration: int = 0) -> bytes:
    return (
        b"\0\0\0\0"
        + b"\0" * 8
        + struct.pack(">I", timescale)
        + struct.pack(">I", duration)
        + b"\0" * 60
    )


def tkhd_payload(duration: int = 0) -> bytes:
    return (
        b"\0\0\0\0"
        + b"\0" * 16
        + struct.pack(">I", duration)
        + b"\0" * 60
    )


def value_at(data: bytes, name: bytes, offset: int) -> int:
    pos = data.find(name)
    return struct.unpack(">I", data[pos + offset : pos + offset + 4])[0]


class SetDurationTests(unittest.TestCase):
    def make_file(self, folder: Path) -> Path:
        payload = (
            box(b"mvhd", timed_payload(1000))
            + box(b"tkhd", tkhd_payload())
            + box(b"mdhd", timed_payload(44100))
        )
        path = folder / "init.mp4"
        path.write_bytes(box(b"ftyp", b"isom\0\0\0\0") + box(b"moov", payload))
        return path

    def test_patches_movie_and_media_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_file(Path(tmp))
            self.assertTrue(set_duration(path, 245))
            data = path.read_bytes()
            self.assertEqual(value_at(data, b"mvhd", 20), 245000)
            self.assertEqual(value_at(data, b"tkhd", 24), 245000)
            self.assertEqual(value_at(data, b"mdhd", 20), 245 * 44100)

    def test_returns_false_for_zero_seconds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_file(Path(tmp))
            self.assertFalse(set_duration(path, 0))

    def test_returns_false_for_missing_file(self):
        self.assertFalse(set_duration(Path("missing.mp4"), 10))

    def test_returns_false_for_invalid_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.mp4"
            path.write_bytes(b"not an mp4")
            self.assertFalse(set_duration(path, 10))


class VkParseTests(unittest.TestCase):
    def test_parses_track_link(self):
        ref = parse("https://vk.com/audio331822730_456244856_260f2b12f1f6af99ac")
        self.assertIsNotNone(ref)
        self.assertEqual(ref.kind, "track")
        self.assertEqual(ref.owner_id, 331822730)
        self.assertEqual(ref.item_id, 456244856)
        self.assertEqual(ref.access_key, "260f2b12f1f6af99ac")

    def test_parses_playlist_link(self):
        ref = parse("https://vk.ru/music/playlist/331822730_109_bf235cfc6dfd4356c0")
        self.assertIsNotNone(ref)
        self.assertEqual(ref.kind, "playlist")
        self.assertEqual(ref.owner_id, 331822730)
        self.assertEqual(ref.item_id, 109)

    def test_parses_my_music(self):
        ref = parse("https://vk.com/audio")
        self.assertIsNotNone(ref)
        self.assertEqual(ref.kind, "my")

    def test_returns_none_for_foreign_link(self):
        self.assertIsNone(parse("https://example.com/audio331822730_456244856"))


class HistoryTests(unittest.TestCase):
    def test_done_record_is_visible(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = History(Path(tmp) / "history.db")
            try:
                track = make_track()
                path = Path(tmp) / "Song.mp3"
                path.write_bytes(b"data")
                history.mark(track, "done", path)
                self.assertTrue(history.is_done(track))
                self.assertEqual(history.stats().get("done"), 1)
            finally:
                history.close()

    def test_failed_retry_keeps_previous_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = History(Path(tmp) / "history.db")
            try:
                track = make_track()
                path = Path(tmp) / "Song.mp3"
                path.write_bytes(b"data")
                history.mark(track, "done", path)
                history.mark(track, "failed", error="network down")
                row = history.get(track)
                self.assertEqual(row["path"], str(path))
                self.assertEqual(row["status"], "failed")
                self.assertFalse(history.is_done(track))
            finally:
                history.close()

    def test_recent_returns_latest_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = History(Path(tmp) / "history.db")
            try:
                for index in range(3):
                    track = make_track(provider_id=f"t{index}")
                    history.mark(track, "done", Path(tmp) / f"t{index}.mp3")
                rows = history.recent(2)
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0]["provider_id"], "t2")
            finally:
                history.close()


class TrackModelTests(unittest.TestCase):
    def test_key_uses_provider_and_id(self):
        self.assertEqual(make_track().key, "demo:track-1")

    def test_artist_fallback(self):
        track = make_track(artists=[])
        self.assertEqual(track.artist, "Unknown artist")

    def test_duration_format(self):
        self.assertEqual(make_track(duration=125).duration_str, "2:05")
        self.assertEqual(make_track(duration=None).duration_str, "--:--")


if __name__ == "__main__":
    unittest.main()

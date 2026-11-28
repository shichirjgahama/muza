from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from muza.audio.mp4 import set_duration


def box(name: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload) + 8) + name + payload


def mvhd_payload(timescale: int, duration: int = 0, version: int = 0) -> bytes:
    if version == 0:
        return (
            b"\0\0\0\0"
            + b"\0" * 8
            + struct.pack(">I", timescale)
            + struct.pack(">I", duration)
            + b"\0" * 60
        )
    return (
        b"\x01\0\0\0"
        + b"\0" * 16
        + struct.pack(">I", timescale)
        + struct.pack(">Q", duration)
        + b"\0" * 60
    )


def tkhd_payload(duration: int = 0, version: int = 0) -> bytes:
    if version == 0:
        return b"\0\0\0\0" + b"\0" * 16 + struct.pack(">I", duration) + b"\0" * 60
    return b"\x01\0\0\0" + b"\0" * 24 + struct.pack(">Q", duration) + b"\0" * 60


def make_file(tmp: Path, version: int = 0) -> Path:
    payload = (
        box(b"mvhd", mvhd_payload(1000, version=version))
        + box(b"tkhd", tkhd_payload(version=version))
        + box(b"mdhd", mvhd_payload(44100, version=version))
    )
    path = tmp / "init.mp4"
    path.write_bytes(box(b"ftyp", b"isom\0\0\0\0") + box(b"moov", payload))
    return path


def value_at(data: bytes, name: bytes, offset: int, width: int) -> int:
    pos = data.find(name)
    start = pos + offset
    if width == 4:
        return struct.unpack(">I", data[start : start + 4])[0]
    return struct.unpack(">Q", data[start : start + 8])[0]


class DurationTests(unittest.TestCase):
    def test_durations_are_patched(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_file(Path(tmp))
            self.assertTrue(set_duration(path, 245))
            data = path.read_bytes()

        self.assertEqual(value_at(data, b"mvhd", 20, 4), 245000)
        self.assertEqual(value_at(data, b"tkhd", 24, 4), 245000)
        self.assertEqual(value_at(data, b"mdhd", 20, 4), 245 * 44100)

    def test_version_one_offsets(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_file(Path(tmp), version=1)
            self.assertTrue(set_duration(path, 60))
            data = path.read_bytes()

        self.assertEqual(value_at(data, b"mvhd", 28, 8), 60000)
        self.assertEqual(value_at(data, b"tkhd", 32, 8), 60000)
        self.assertEqual(value_at(data, b"mdhd", 28, 8), 60 * 44100)

    def test_file_without_moov_is_left_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plain.mp4"
            path.write_bytes(b"not a real mp4")
            self.assertFalse(set_duration(path, 10))
            self.assertEqual(path.read_bytes(), b"not a real mp4")

    def test_zero_duration_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_file(Path(tmp))
            self.assertFalse(set_duration(path, 0))
            self.assertFalse(set_duration(path, None))


if __name__ == "__main__":
    unittest.main()

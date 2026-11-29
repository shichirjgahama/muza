from __future__ import annotations

import struct
import tempfile
from pathlib import Path

from muza.audio.mp4 import set_duration
from muza.cli import _parse_selection
from muza.logging_setup import redact


def _box(name: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload) + 8) + name + payload


def _make_mp4(folder: Path) -> Path:
    mvhd = (
        b"\0\0\0\0"
        + b"\0" * 8
        + struct.pack(">I", 1000)
        + struct.pack(">I", 0)
        + b"\0" * 60
    )
    payload = _box(b"mvhd", mvhd) + _box(b"tkhd", b"\0\0\0\0" + b"\0" * 76)
    path = folder / "init.mp4"
    path.write_bytes(_box(b"ftyp", b"isom\0\0\0\0") + _box(b"moov", payload))
    return path


def main() -> None:
    picked = _parse_selection("1,3-4", 5)
    print("picked:", picked)

    with tempfile.TemporaryDirectory() as folder:
        path = _make_mp4(Path(folder))
        changed = set_duration(path, 245)
        print("duration patched:", changed)

    cleaned = redact("GET /search?token=secret-value&limit=5")
    print("redacted:", cleaned)


if __name__ == "__main__":
    main()

from __future__ import annotations

import logging
import struct
from pathlib import Path

logger = logging.getLogger(__name__)


SCAN_LIMIT = 2 * 1024 * 1024


def _find(data: bytes, name: bytes) -> int | None:
    pos = data.find(name)
    if pos < 4:
        return None
    size = struct.unpack(">I", data[pos - 4 : pos])[0]
    if size < 8:
        return None
    return pos


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack(">I", data[offset : offset + 4])[0]


def _write(data: bytearray, offset: int, value: int, width: int) -> bool:
    if offset + width > len(data):
        return False
    if width == 4:
        data[offset : offset + 4] = struct.pack(">I", value)
    else:
        data[offset : offset + 8] = struct.pack(">Q", value)
    return True


def _timed_box(data: bytes, pos: int) -> tuple[int, int, int] | None:

    version = data[pos + 4]
    if version == 0:
        return _u32(data, pos + 16), pos + 20, 4
    if version == 1:
        return _u32(data, pos + 24), pos + 28, 8
    return None


def _tkhd_duration(data: bytes, pos: int) -> tuple[int, int] | None:

    version = data[pos + 4]
    if version == 0:
        return pos + 24, 4
    if version == 1:
        return pos + 32, 8
    return None


def set_duration(path: Path, seconds: int | None) -> bool:

    if not seconds or seconds <= 0:
        return False
    try:
        data = bytearray(Path(path).read_bytes())
    except OSError:
        return False
    if not data:
        return False

    head = bytes(data[:SCAN_LIMIT])
    mvhd = _find(head, b"mvhd")
    if mvhd is None:
        return False
    movie = _timed_box(head, mvhd)
    if movie is None:
        return False
    movie_timescale = movie[0]
    if not movie_timescale:
        return False

    changed = _write(data, movie[1], seconds * movie_timescale, movie[2])

    tkhd = _find(head, b"tkhd")
    if tkhd is not None:
        field = _tkhd_duration(head, tkhd)
        if field is not None:
            changed = _write(data, field[0], seconds * movie_timescale, field[1]) or changed

    mdhd = _find(head, b"mdhd")
    if mdhd is not None:
        media = _timed_box(head, mdhd)
        if media is not None and media[0]:
            changed = _write(data, media[1], seconds * media[0], media[2]) or changed

    if not changed:
        return False
    try:
        Path(path).write_bytes(data)
    except OSError as exc:
        logger.warning("mp4 duration not written: path=%s error=%s", path, exc)
        return False
    logger.debug("mp4 duration patched: path=%s seconds=%d", path, seconds)
    return True

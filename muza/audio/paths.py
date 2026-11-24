from __future__ import annotations

import re
from pathlib import Path

from ..core.models import Track

INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
SEPARATORS = re.compile(r"[\\/]+")
RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

MAX_COMPONENT = 80
MAX_TOTAL_PATH = 240


def sanitize(value: str, max_length: int = MAX_COMPONENT) -> str:

    cleaned = INVALID_CHARS.sub("_", str(value))
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        cleaned = "Unknown"
    if cleaned.split(".")[0].upper() in RESERVED_NAMES:
        cleaned = f"_{cleaned}"
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip(" .")
    return cleaned


class _Values(dict):

    def __missing__(self, key: str) -> str:
        return ""


def build_path(root: Path, track: Track, template: str, ext: str) -> Path:

    if not track.track_number:

        template = re.sub(r"\{track(:[^}]*)?\}\s*[-–—.]?\s*", "", template, count=1)

    values = _Values(
        artist=sanitize(track.artist),
        album=sanitize(track.album or "Singles"),
        title=sanitize(track.title),
        track=track.track_number or 0,
        disc=track.disc_number or 1,
        year=track.year or "",
    )

    try:
        relative = template.format_map(values)
    except (ValueError, IndexError, KeyError):

        relative = "{artist}/{album}/{track:02d} - {title}".format_map(values)

    parts = [sanitize(p) for p in SEPARATORS.split(relative) if p.strip()]
    if not parts:
        parts = [sanitize(track.title)]

    filename = parts[-1]
    if not filename.lower().endswith(f".{ext}"):
        filename = f"{filename}.{ext}"

    path = root.joinpath(*parts[:-1], filename)

    if len(str(path)) > MAX_TOTAL_PATH:

        room = MAX_TOTAL_PATH - len(str(path)) + len(filename) - len(ext) - 1
        filename = f"{filename[: max(20, room)].rstrip(' .')}.{ext}"
        path = root.joinpath(*parts[:-1], filename)

    return path

from __future__ import annotations

from pathlib import Path

from ..core.models import Track
from ..errors import MuzaError

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


class TagWriteError(MuzaError):
    pass


def write_tags(path: Path, track: Track, cover: bytes | None = None) -> None:
    suffix = path.suffix.lower()
    try:
        if suffix == ".mp3":
            _write_mp3(path, track, cover)
        elif suffix == ".flac":
            _write_flac(path, track, cover)
        elif suffix in {".m4a", ".mp4", ".aac"}:
            _write_mp4(path, track, cover)
        elif suffix in {".ogg", ".opus"}:
            _write_ogg(path, track, cover)

    except Exception as exc:
        raise TagWriteError(f"{path.name}: {exc}") from exc


def _mime(cover: bytes) -> str:
    return "image/png" if cover.startswith(PNG_MAGIC) else "image/jpeg"


def _common_values(track: Track) -> dict[str, str]:
    values = {"title": track.title, "artist": track.artist}
    if track.album:
        values["album"] = track.album
    if track.year:
        values["date"] = str(track.year)
    if track.track_number:
        values["tracknumber"] = str(track.track_number)
    if track.disc_number:
        values["discnumber"] = str(track.disc_number)
    return values


def _write_mp3(path: Path, track: Track, cover: bytes | None) -> None:
    from mutagen.id3 import (
        APIC,
        ID3,
        TALB,
        TDRC,
        TIT2,
        TPE1,
        TPOS,
        TRCK,
        ID3NoHeaderError,
    )

    try:
        tags = ID3(path)
        tags.delete()
    except ID3NoHeaderError:
        tags = ID3()

    tags.add(TIT2(encoding=3, text=track.title))
    tags.add(TPE1(encoding=3, text=[a for a in track.artists if a] or [track.artist]))
    if track.album:
        tags.add(TALB(encoding=3, text=track.album))
    if track.year:
        tags.add(TDRC(encoding=3, text=str(track.year)))
    if track.track_number:
        tags.add(TRCK(encoding=3, text=str(track.track_number)))
    if track.disc_number:
        tags.add(TPOS(encoding=3, text=str(track.disc_number)))
    if cover:
        tags.add(APIC(encoding=3, mime=_mime(cover), type=3, desc="Cover", data=cover))
    tags.save(path)


def _write_flac(path: Path, track: Track, cover: bytes | None) -> None:
    from mutagen.flac import FLAC, Picture

    audio = FLAC(path)
    audio.clear()
    for key, value in _common_values(track).items():
        audio[key] = value
    if cover:
        picture = Picture()
        picture.type = 3
        picture.mime = _mime(cover)
        picture.desc = "Cover"
        picture.data = cover
        audio.clear_pictures()
        audio.add_picture(picture)
    audio.save()


def _write_mp4(path: Path, track: Track, cover: bytes | None) -> None:
    from mutagen.mp4 import MP4, MP4Cover

    audio = MP4(path)
    audio.clear()
    audio["\xa9nam"] = [track.title]
    audio["\xa9ART"] = [a for a in track.artists if a] or [track.artist]
    if track.album:
        audio["\xa9alb"] = [track.album]
    if track.year:
        audio["\xa9day"] = [str(track.year)]
    if track.track_number:
        audio["trkn"] = [(track.track_number, 0)]
    if track.disc_number:
        audio["disk"] = [(track.disc_number, 0)]
    if cover:
        image_format = (
            MP4Cover.FORMAT_PNG if cover.startswith(PNG_MAGIC) else MP4Cover.FORMAT_JPEG
        )
        audio["covr"] = [MP4Cover(cover, imageformat=image_format)]
    audio.save()


def _write_ogg(path: Path, track: Track, cover: bytes | None) -> None:
    import base64

    from mutagen.flac import Picture

    if path.suffix.lower() == ".opus":
        from mutagen.oggopus import OggOpus as Container
    else:
        from mutagen.oggvorbis import OggVorbis as Container

    audio = Container(path)
    audio.clear()
    for key, value in _common_values(track).items():
        audio[key] = value
    if cover:
        picture = Picture()
        picture.type = 3
        picture.mime = _mime(cover)
        picture.desc = "Cover"
        picture.data = cover
        audio["metadata_block_picture"] = [
            base64.b64encode(picture.write()).decode("ascii")
        ]
    audio.save()

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin

import requests

from ..errors import MuzaError

try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
except ImportError:
    Cipher = None

CHUNK = 64 * 1024
ATTRIBUTE_RE = re.compile(r'([A-Z0-9-]+)=("[^"]*"|[^,]*)')
MAX_PLAYLIST_DEPTH = 3

logger = logging.getLogger(__name__)


class HlsError(MuzaError):
    pass


@dataclass(frozen=True)
class Segment:
    url: str
    key_url: str | None = None
    iv: bytes | None = None
    byte_range: tuple[int, int] | None = None


@dataclass
class MediaPlaylist:
    segments: list[Segment] = field(default_factory=list)
    init_segment: Segment | None = None
    is_fmp4: bool = False
    variants: list[tuple[int, str]] = field(default_factory=list)

    @property
    def extension(self) -> str:

        return "m4a" if self.is_fmp4 else "ts"


def _attributes(line: str) -> dict[str, str]:
    _, _, value = line.partition(":")
    return {
        match.group(1): match.group(2).strip('"')
        for match in ATTRIBUTE_RE.finditer(value)
    }


def _parse_iv(value: str | None) -> bytes | None:
    if not value:
        return None
    raw = value[2:] if value.lower().startswith("0x") else value
    return bytes.fromhex(raw.zfill(32))


def _parse_range(
    value: str | None, url: str, offsets: dict[str, int]
) -> tuple[int, int] | None:
    if not value:
        return None
    length_text, _, offset_text = value.partition("@")
    try:
        length = int(length_text)
    except ValueError as exc:
        raise HlsError(f"некорректный EXT-X-BYTERANGE: {value}") from exc
    start = int(offset_text) if offset_text else offsets.get(url, 0)
    offsets[url] = start + length
    return start, start + length - 1


def parse_media_playlist(text: str, base_url: str) -> MediaPlaylist:

    playlist = MediaPlaylist()
    key_url: str | None = None
    key_iv: bytes | None = None
    sequence = 0
    pending_range: str | None = None
    pending_bandwidth: int | None = None
    offsets: dict[str, int] = {}

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("#EXT-X-KEY"):
            attrs = _attributes(line)
            method = attrs.get("METHOD", "NONE").upper()
            if method == "NONE":
                key_url, key_iv = None, None
            elif method == "AES-128":
                uri = attrs.get("URI")
                if not uri:
                    raise HlsError("#EXT-X-KEY без URI")
                key_url = urljoin(base_url, uri)
                key_iv = _parse_iv(attrs.get("IV"))
            else:
                raise HlsError(f"шифрование {method} не поддерживается")
            continue

        if line.startswith("#EXT-X-MEDIA-SEQUENCE"):
            sequence = int(line.split(":", 1)[1])
            continue

        if line.startswith("#EXT-X-STREAM-INF"):
            pending_bandwidth = int(_attributes(line).get("BANDWIDTH", "0") or 0)
            continue

        if line.startswith("#EXT-X-MAP"):
            uri = _attributes(line).get("URI")
            if uri:
                playlist.init_segment = Segment(
                    url=urljoin(base_url, uri), key_url=key_url, iv=key_iv
                )
                playlist.is_fmp4 = True
            continue

        if line.startswith("#EXT-X-BYTERANGE"):
            pending_range = line.split(":", 1)[1]
            continue

        if line.startswith("#"):
            continue

        url = urljoin(base_url, line)

        if pending_bandwidth is not None:
            playlist.variants.append((pending_bandwidth, url))
            pending_bandwidth = None
            continue

        playlist.segments.append(
            Segment(
                url=url,
                key_url=key_url,
                iv=key_iv or sequence.to_bytes(16, "big"),
                byte_range=_parse_range(pending_range, url, offsets),
            )
        )
        sequence += 1
        pending_range = None

    return playlist


def _text(session: requests.Session, url: str, timeout: int) -> str:
    try:
        response = session.get(url, timeout=timeout)
        response.raise_for_status()
        return response.text
    except requests.RequestException as exc:
        raise HlsError(f"не удалось получить плейлист: {exc}") from exc


def _key(session: requests.Session, url: str, timeout: int) -> bytes:
    try:
        response = session.get(url, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise HlsError(f"не удалось получить ключ AES-128: {exc}") from exc
    if len(response.content) != 16:
        raise HlsError(f"ключ AES-128 должен быть 16 байт, получено {len(response.content)}")
    return response.content


def _bytes(
    session: requests.Session, segment: Segment, timeout: int
) -> bytes:
    headers = {}
    if segment.byte_range is not None:
        start, end = segment.byte_range
        headers["Range"] = f"bytes={start}-{end}"
    try:
        response = session.get(segment.url, headers=headers, timeout=timeout)
        response.raise_for_status()
        return response.content
    except requests.RequestException as exc:
        raise HlsError(f"сегмент не загрузился: {exc}") from exc


def load(
    url: str, session: requests.Session, timeout: int = 30, depth: int = 0
) -> MediaPlaylist:

    if depth > MAX_PLAYLIST_DEPTH:
        raise HlsError("слишком глубокая вложенность плейлистов")

    text = _text(session, url, timeout)
    stripped = text.lstrip()

    if stripped.startswith("{"):
        try:
            payload = json.loads(stripped)
        except ValueError as exc:
            raise HlsError(f"некорректный JSON-локатор плейлиста: {exc}") from exc
        media_url = payload.get("url") if isinstance(payload, dict) else None
        if not media_url:
            raise HlsError("в JSON-ответе нет ссылки на плейлист")
        return load(str(media_url), session, timeout, depth + 1)

    playlist = parse_media_playlist(text, url)

    if playlist.variants:
        best_url = max(playlist.variants, key=lambda item: item[0])[1]
        logger.debug("hls variant selected: bandwidth=%s", max(playlist.variants)[0])
        return load(best_url, session, timeout, depth + 1)

    if not playlist.segments:
        raise HlsError("в плейлисте нет сегментов (live-поток не поддерживается)")

    logger.debug(
        "hls playlist loaded: segments=%d fmp4=%s encrypted=%s",
        len(playlist.segments),
        playlist.is_fmp4,
        any(segment.key_url for segment in playlist.segments),
    )
    return playlist


def _decrypt(data: bytes, key: bytes, iv: bytes | None) -> bytes:
    if Cipher is None:
        raise HlsError("для AES-128 нужен пакет cryptography")
    if iv is None:
        raise HlsError("зашифрованный сегмент без IV")

    decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    plain = decryptor.update(data) + decryptor.finalize()

    padding = plain[-1] if plain else 0
    if 1 <= padding <= 16 and plain[-padding:] == bytes([padding]) * padding:
        return plain[:-padding]
    return plain


def download(
    playlist: MediaPlaylist,
    destination: Path,
    session: requests.Session,
    timeout: int = 30,
    on_progress: Callable[[int, int], None] | None = None,
) -> Path:

    keys: dict[str, bytes] = {}
    items = ([playlist.init_segment] if playlist.init_segment else []) + playlist.segments
    total = len(items)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with open(destination, "wb") as handle:
        for index, segment in enumerate(items, start=1):
            data = _bytes(session, segment, timeout)
            if segment.key_url:
                if segment.key_url not in keys:
                    keys[segment.key_url] = _key(session, segment.key_url, timeout)
                data = _decrypt(data, keys[segment.key_url], segment.iv)
            handle.write(data)
            if on_progress:
                on_progress(index, total)

    return destination


def is_hls(url: str) -> bool:
    return ".m3u8" in url.split("?")[0].lower()

from __future__ import annotations

import logging
import threading
import zlib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import requests

from ..audio.paths import sanitize
from ..config import APP_DIR, Settings
from ..core.models import Track
from ..downloader import Downloader
from ..errors import MuzaError, NotFoundError, ValidationError
from ..providers import available_providers, create_provider
from ..providers.soundcloud import parse_link as parse_soundcloud_link
from ..providers.yandex import parse_link as parse_yandex_link
from ..storage.db import History
from ..validation import require_text, validate_link
from ..vk_links import parse as parse_link

logger = logging.getLogger(__name__)

DEEZER_API = "https://api.deezer.com"
SESSION = requests.Session()
LOCK = threading.Lock()
TRACKS: dict[str, Track] = {}
IDS: dict[str, str] = {}
COUNTER = [0]


def _settings() -> Settings:
    return Settings()


def _register(track: Track) -> dict:

    with LOCK:
        key = track.key
        if key not in IDS:
            COUNTER[0] += 1
            ident = f"mz{COUNTER[0]:06d}"
            IDS[key] = ident
            TRACKS[ident] = track

    ident = IDS[key]
    artist = track.artist

    if track.provider != "deezer":
        artist = f"[{track.provider}] {artist}"

    return {
        "id": ident,
        "title": track.title,
        "artist": artist,

        "artist_id": zlib.crc32(artist.encode("utf-8")) % 1_000_000,
        "cover": track.cover_url or "",
        "duration": track.duration or 0,
    }


def _deezer(path: str, **params) -> dict:

    try:
        response = SESSION.get(DEEZER_API + path, params=params, timeout=15)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError):
        return {}


def _search_yandex(query: str, limit: int, offset: int) -> dict:
    validate_link(query)
    result = yandex_collection(query, limit=limit, offset=offset)
    if result.get("error"):
        return {"data": [], "total": 0, "error": result["error"]}
    return {
        "data": result["data"],
        "total": result["total"],
        "next_offset": result["next_offset"],
        "collection": {
            "title": result.get("title") or "Без названия",
            "kind": result.get("kind") or "playlist",
            "provider": result.get("provider") or "yandex",
            "total": result["total"],
        },
    }


def _search_soundcloud(query: str, limit: int, offset: int) -> dict:
    try:
        validate_link(query)
        provider = create_provider("soundcloud", _settings())
        resolved = provider.resolve_collection(query, limit=limit, offset=offset)
        return {
            "data": [_register(track) for track in resolved.tracks],
            "total": resolved.total,
            "next_offset": resolved.next_offset,
            "collection": {
                "title": resolved.title or "Без названия",
                "kind": resolved.kind,
                "provider": "soundcloud",
                "total": resolved.total,
            },
        }
    except MuzaError as exc:
        logger.warning("soundcloud search rejected: %s", exc)
        return {"data": [], "total": 0, "error": exc.user_text()}


def _search_vk(query: str, limit: int) -> dict | None:
    ref = parse_link(query)
    if ref is None:
        return None
    try:
        if "http" in query.lower():
            validate_link(query)
        provider = create_provider("vk", _settings())
        resolved = provider.resolve_ref(ref, limit=max(limit, 100))
        found = [_register(track) for track in resolved.tracks]
        return {
            "data": found,
            "total": len(found),
            "warning": f"VK: {resolved.title or ''}, {resolved.total} треков",
        }
    except MuzaError as exc:
        logger.warning("vk search rejected: %s", exc)
        return {"data": [], "total": 0, "error": exc.user_text()}


def _search(
    query: str,
    limit: int,
    providers: list[str] | None = None,
    offset: int = 0,
) -> dict:
    query = require_text(query, "Поисковый запрос", max_length=200)
    names = providers if providers is not None else sorted(available_providers())

    if parse_yandex_link(query) is not None and "yandex" in names:
        return _search_yandex(query, limit, offset)

    if parse_soundcloud_link(query) is not None and "soundcloud" in names:
        return _search_soundcloud(query, limit, offset)

    if "vk" in names and "vk" in available_providers():
        result = _search_vk(query, limit)
        if result is not None:
            return result

    found: list[dict] = []
    for name in names:
        if name not in available_providers():
            continue
        try:
            provider = create_provider(name, _settings())
            found.extend(
                _register(track) for track in provider.search(query, limit=limit)
            )
        except Exception as exc:
            logger.warning("provider search failed: name=%s error=%s", name, exc)
            continue

    unique: dict[str, dict] = {}
    for item in found:
        unique.setdefault((item["title"], item["artist"]), item)
    items = list(unique.values())
    logger.info(
        "desktop search: query=%r providers=%s results=%d",
        query,
        ",".join(names),
        len(items),
    )
    return {"data": items, "total": len(items)}


def register_raw(raw: dict) -> dict:

    ident = f"dz{raw.get('id')}"
    with LOCK:
        if ident not in TRACKS:
            artist = ((raw.get("artist") or {}).get("name") or "").strip() or "Unknown artist"
            album = raw.get("album") if isinstance(raw.get("album"), dict) else {}
            TRACKS[ident] = Track(
                provider="deezer",
                provider_id=str(raw.get("id")),
                title=raw.get("title") or "Без названия",
                artists=[artist],
                album=album.get("title") or None,
                duration=raw.get("duration"),
                cover_url=album.get("cover_medium") or None,
                stream_url=raw.get("preview") or "",
                ext="mp3",
            )
            IDS[f"deezer:{raw.get('id')}"] = ident

    artist_obj = raw.get("artist") if isinstance(raw.get("artist"), dict) else {}
    artist = (artist_obj.get("name") or "").strip() or "Unknown artist"

    try:
        artist_id = int(artist_obj.get("id") or 0) or zlib.crc32(artist.encode("utf-8")) % 1_000_000
    except (TypeError, ValueError):
        artist_id = zlib.crc32(artist.encode("utf-8")) % 1_000_000
    return {
        "id": ident,
        "title": raw.get("title") or "Без названия",
        "artist": artist,
        "artist_id": artist_id,
        "cover": ((raw.get("album") or {}).get("cover_medium") or ""),
        "duration": raw.get("duration") or 0,
    }


def yandex_collection(ident: str, limit: int = 150, offset: int = 0) -> dict:

    from ..providers.yandex import YandexProvider

    try:
        settings = _settings()
        resolved = YandexProvider(settings).resolve_collection(
            ident, limit=limit, offset=offset
        )
        return {
            "data": [_register(track) for track in resolved.tracks],
            "total": resolved.total,
            "title": resolved.title,
            "kind": resolved.kind,
            "provider": "yandex",
            "next_offset": resolved.next_offset,
            "error": None,
        }
    except Exception as exc:
        return {"data": [], "total": 0, "error": str(exc)}


def sources() -> list[dict]:

    settings = _settings()
    result = []
    for name, cls in sorted(available_providers().items()):
        ok, reason = cls.is_available(settings)
        if not ok:
            continue
        result.append(
            {
                "name": name,
                "title": cls.title,
                "configured": True,
                "reason": reason,
            }
        )
    return result


def _vk_provider():
    return create_provider("vk", _settings())


def vk_my(limit: int = 150, offset: int = 0) -> dict:

    try:
        provider = _vk_provider()
        tracks, total, next_offset = provider.my_music(limit=limit, offset=offset)
        return {
            "data": [_register(track) for track in tracks],
            "total": total,
            "next_offset": next_offset,
        }
    except Exception as exc:
        return {"data": [], "total": 0, "error": str(exc)}


def vk_playlists() -> dict:

    try:
        provider = _vk_provider()
        owner = provider.current_user_id()
        if owner is None:
            return {"data": [], "error": "не удалось определить id аккаунта"}
        items = provider.playlists(owner)
        return {
            "data": [
                {
                    "id": f"{pl.get('owner_id')}_{pl.get('id')}_{pl.get('access_key', '')}",
                    "title": pl.get("title") or "Без названия",
                    "count": pl.get("count") or 0,
                }
                for pl in items
            ],
            "total": len(items),
        }
    except Exception as exc:
        return {"data": [], "error": str(exc)}


def vk_playlist(ident: str, limit: int = 150, offset: int = 0) -> dict:

    ref = parse_link(ident, kind="playlist")
    if ref is None:
        return {"data": [], "error": "некорректный id плейлиста"}
    try:
        resolved = _vk_provider().resolve_ref(ref, limit=limit, offset=offset)
        return {
            "data": [_register(track) for track in resolved.tracks],
            "title": resolved.title,
            "total": resolved.total,
            "next_offset": resolved.next_offset,
        }
    except Exception as exc:
        return {"data": [], "error": str(exc)}


def api(path: str, **params: Any) -> dict:

    if path == "/vk/my":
        return vk_my(int(params.get("limit", 150)), int(params.get("offset", 0)))
    if path == "/vk/playlists":
        return vk_playlists()
    if path.startswith("/vk/playlist/"):
        return vk_playlist(
            path.rsplit("/", 1)[1],
            int(params.get("limit", 150)),
            int(params.get("offset", 0)),
        )
    if path == "/search":
        raw = params.get("providers")
        if isinstance(raw, str):
            raw = [item.strip() for item in raw.split(",") if item.strip()]
        return _search(
            str(params.get("q", "")),
            int(params.get("limit", 30)),
            raw,
            int(params.get("offset", 0)),
        )

    return _deezer(path, **params)


def has(track_dict: dict) -> bool:

    return track_dict.get("id") in TRACKS


def download_track(
    track_dict: dict,
    out_dir: Path,
    on_progress: Callable[[int, int], None] | None = None,
) -> Path:

    track = TRACKS.get(track_dict.get("id"))
    if track is None:
        logger.warning("desktop download rejected: track not found")
        raise NotFoundError("Трек не найден в результатах поиска")
    if not track.stream_url:
        logger.warning(
            "desktop download rejected: no stream for %s", track_dict.get("id")
        )
        raise ValidationError("У трека нет ссылки на поток")

    logger.info(
        "desktop download requested: provider=%s id=%s out=%s",
        track.provider,
        track.provider_id,
        out_dir,
    )
    settings = replace(
        _settings(),
        template="{title}",
        db_path=APP_DIR / "desktop.db",
    )
    history = History(settings.db_path)
    try:
        progress = None
        if on_progress is not None:
            def progress(found_track, done, total) -> None:
                on_progress(done, total)

        result = Downloader(settings, history).download(
            [track], out_dir=out_dir, on_progress=progress
        )[0]
        if not result.ok or result.path is None:
            raise MuzaError(result.error or "не удалось скачать трек")

        name = f"{sanitize(track.artist)} - {sanitize(track.title)}"
        target = out_dir / f"{name}{result.path.suffix}"
        if target.exists() and target != result.path:
            target = out_dir / f"{name} ({track_dict['id']}){result.path.suffix}"
        if result.path != target:
            result.path.replace(target)

        history.mark(track, "done", target)
    finally:
        history.close()

    logger.info("desktop download finished: path=%s", target)
    return target


def clear() -> None:
    with LOCK:
        TRACKS.clear()
        IDS.clear()
        COUNTER[0] = 0

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path
from typing import Any

import requests

from .. import providers as _providers
from ..config import APP_DIR, Settings
from ..core.models import Track
from ..core.provider import ProviderError, available_providers, create_provider
from ..downloader import Downloader
from ..storage.db import History
from ..vk_links import parse as parse_link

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
        "artist": {"name": artist, "id": 0},
        "album": {
            "title": track.album or "",
            "cover_medium": track.cover_url or "",
            "cover_small": track.cover_url or "",
        },
        "duration": track.duration or 0,
    }


def _deezer(path: str, **params) -> dict:

    try:
        response = SESSION.get(DEEZER_API + path, params=params, timeout=15)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError):
        return {}


def _search(query: str, limit: int, providers: list[str] | None = None) -> dict:
    found: list[dict] = []
    names = providers if providers is not None else sorted(available_providers())

    ref = parse_link(query)
    if ref is not None and "vk" in names and "vk" in available_providers():
        try:
            provider = create_provider("vk", _settings())
            resolved = provider.resolve_ref(ref, limit=max(limit, 100))
            found = [_register(track) for track in resolved.tracks]
            return {
                "data": found,
                "total": len(found),
                "warning": f"VK: {resolved.title or ''}, {resolved.total} треков",
            }
        except ProviderError as exc:
            return {"data": [], "total": 0, "error": str(exc)}

    for name in names:
        if name not in available_providers():
            continue
        try:
            provider = create_provider(name, _settings())
            found.extend(
                _register(track) for track in provider.search(query, limit=limit)
            )
        except Exception:
            continue

    unique: dict[str, dict] = {}
    for item in found:
        unique.setdefault((item["title"], item["artist"]["name"]), item)
    items = list(unique.values())
    return {"data": items, "total": len(items)}


def sources() -> list[dict]:

    settings = _settings()
    result = []
    for name, cls in sorted(available_providers().items()):
        ok, reason = cls.is_available(settings)
        result.append(
            {
                "name": name,
                "title": cls.title,
                "available": ok,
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
        return _search(str(params.get("q", "")), int(params.get("limit", 30)), raw)

    if path.startswith("/track/") and path.count("/") == 2:
        ident = path.rsplit("/", 1)[1]
        track = TRACKS.get(ident)
        if track is not None:
            return {"preview": track.stream_url or "", "title": track.title}

    return _deezer(path, **params)


def has(track_dict: dict) -> bool:

    return track_dict.get("id") in TRACKS


def download_track(track_dict: dict, out_dir: Path) -> Path:

    track = TRACKS.get(track_dict.get("id"))
    if track is None or not track.stream_url:
        raise RuntimeError("у трека нет ссылки на поток")

    settings = replace(
        _settings(),
        template="{title}",
        db_path=APP_DIR / "desktop.db",
    )
    history = History(settings.db_path)
    try:
        result = Downloader(settings, history).download([track], out_dir=out_dir)[0]
    finally:
        history.close()

    if not result.ok or result.path is None:
        raise RuntimeError(result.error or "не удалось скачать трек")

    target = out_dir / f"{track_dict['id']}{result.path.suffix}"
    if result.path != target:
        result.path.replace(target)
    return target


def play_url(track_dict: dict, cache_dir: Path) -> str:

    return download_track(track_dict, cache_dir).as_uri()


def clear() -> None:
    with LOCK:
        TRACKS.clear()
        IDS.clear()
        COUNTER[0] = 0

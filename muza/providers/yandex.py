from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import re
import time
from dataclasses import dataclass, field

import requests

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register

logger = logging.getLogger(__name__)

API = "https://api.music.yandex.net"


SIGN_KEY = "kzqU4XhfCaY6B6JTHODeq5"
DESKTOP_CLIENT = "YandexMusicDesktopAppWindows/5.95.0"

OAUTH_URL = (
    "https://oauth.yandex.ru/authorize"
    "?response_type=token&client_id=23cabbbdc6cd418abb4b39c32c41195d"
)

TRACK_PATH = re.compile(r"/(?:album/\d+/)?track/(\d+)")
ALBUM_PATH = re.compile(r"/album/(\d+)")
PLAYLIST_PATH = re.compile(r"/users/([^/]+)/playlists/(\d+)")
PLAYLIST_UUID_PATH = re.compile(r"/playlists/([0-9a-fA-F-]{36})")


@dataclass
class Resolved:

    kind: str
    tracks: list[Track] = field(default_factory=list)
    title: str | None = None
    total: int = 0
    next_offset: int = 0


def _cover(uri: str | None) -> str | None:
    if not uri:
        return None
    return "https://" + uri.replace("%%", "400x400")


def _xml_tag(xml: str, name: str) -> str | None:
    match = re.search(rf"<{name}>(.*?)</{name}>", xml)
    return match.group(1) if match else None


def parse_link(url: str) -> tuple[str, str, str] | None:

    text = (url or "").strip()
    if "music.yandex." not in text:
        return None
    playlist = PLAYLIST_PATH.search(text)
    if playlist:
        return "playlist", playlist.group(2), playlist.group(1)
    playlist_uuid = PLAYLIST_UUID_PATH.search(text)
    if playlist_uuid:
        return "playlist", playlist_uuid.group(1), ""
    track = TRACK_PATH.search(text)
    if track:
        return "track", track.group(1), ""
    album = ALBUM_PATH.search(text)
    if album:
        return "album", album.group(1), ""
    return None


@register
class YandexProvider(Provider):
    name = "yandex"
    title = "Яндекс Музыка (MP3 320, свой токен)"

    @classmethod
    def is_available(cls, settings) -> tuple[bool, str]:
        if not settings.yandex_token:
            return False, f"не задан YANDEX_TOKEN ({OAUTH_URL})"
        return True, ""

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self._session = requests.Session()
        self._session.headers.update(
            {
                "Authorization": f"OAuth {settings.yandex_token}",
                "User-Agent": "muza/0.1",
                "X-Yandex-Music-Client": DESKTOP_CLIENT,
            }
        )

    def _get(self, path: str, params: dict | None = None):
        try:
            response = self._session.get(
                API + path, params=params, timeout=self.settings.timeout
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"Яндекс Музыка {path}: {exc}") from exc

    def _to_track(self, item: dict) -> Track:

        if isinstance(item.get("track"), dict):
            item = item["track"]
        albums = item.get("albums") or []
        album = albums[0] if albums and isinstance(albums[0], dict) else {}
        artists = [
            entry.get("name", "").strip()
            for entry in item.get("artists") or []
            if isinstance(entry, dict) and entry.get("name")
        ]
        track_id = str(item.get("id", ""))
        position = item.get("position")
        if position is None and isinstance(item.get("trackPosition"), dict):
            position = item["trackPosition"].get("index")
        return Track(
            provider=self.name,
            provider_id=track_id,
            title=item.get("title") or "Без названия",
            artists=artists,
            album=album.get("title") or None,
            year=album.get("year") or None,
            duration=(int(item.get("durationMs") or 0) // 1000) or None,
            track_number=position or None,
            cover_url=_cover(album.get("coverUri") or item.get("coverUri")),
            page_url=f"https://music.yandex.ru/track/{track_id}",
            ext="mp3",
        )

    def _with_url(self, track: Track) -> Track:

        try:
            track.stream_url = self.download_url(track.provider_id)
        except ProviderError:
            track.stream_url = None
        return track

    def search(self, query: str, limit: int = 10) -> list[Track]:
        link = parse_link(query)
        if link is not None:
            return self.resolve_collection(query, limit=limit).tracks

        payload = self._get(
            "/search", {"text": query, "type": "track", "page": 0}
        )
        result = payload.get("result") if isinstance(payload, dict) else None
        block = (result or {}).get("tracks") or {}
        items = block.get("results") or []
        tracks: list[Track] = []
        for item in items[: max(1, limit)]:
            if not isinstance(item, dict):
                continue
            ready = self._with_url(self._to_track(item))
            if ready is not None:
                tracks.append(ready)
        logger.info(
            "yandex search: query=%r limit=%d results=%d", query, limit, len(tracks)
        )
        return tracks

    def resolve(self, url: str) -> Track | None:
        link = parse_link(url)
        if link is None or link[0] != "track":
            return None
        payload = self._get("/tracks", {"track-ids": link[1]})
        items = payload.get("result") if isinstance(payload, dict) else None
        if isinstance(items, dict):
            items = [items]
        if not items:
            return None
        return self._with_url(self._to_track(items[0]))

    def resolve_collection(
        self, url: str, limit: int = 100, offset: int = 0
    ) -> Resolved:

        link = parse_link(url)
        if link is None:
            raise ProviderError(f"Это не ссылка Яндекс Музыки: {url}")

        kind, ident, owner = link
        offset = max(0, offset)
        if kind == "track":
            track = self.resolve(url)
            if track is None:
                raise ProviderError("Яндекс Музыка: трек не найден")
            return Resolved("track", [track], track.title, 1, 1)

        if kind == "album":
            payload = self._get(f"/albums/{ident}/with-tracks")
            album = payload.get("result") if isinstance(payload, dict) else None
            if not album:
                raise ProviderError("Яндекс Музыка: альбом не найден")
            all_items = album.get("tracks") or []
            if not all_items:
                all_items = [
                    track
                    for volume in album.get("volumes") or []
                    for track in volume
                ]
            title = album.get("title")
        else:
            if owner:
                payload = self._get(f"/users/{owner}/playlists/{ident}")
            else:
                payload = self._get(f"/playlist/{ident}")
            result = payload.get("result") if isinstance(payload, dict) else None
            playlist = None
            if isinstance(result, dict):
                playlist = result.get("playlist") or result
            if not playlist:
                raise ProviderError("Яндекс Музыка: плейлист не найден")
            all_items = playlist.get("tracks") or []
            title = playlist.get("title")

        total = len(all_items)
        items = all_items[offset : offset + max(1, limit)]
        tracks: list[Track] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            ready = self._with_url(self._to_track(item))
            if ready is not None:
                tracks.append(ready)
        logger.info(
            "yandex collection resolved: kind=%s title=%r total=%d page=%d",
            kind,
            title,
            total,
            len(tracks),
        )
        return Resolved(kind, tracks, title, total, offset + len(items))

    def download_url(self, track_id: str) -> str:

        url = self._file_info_url(track_id)
        if url:
            return url
        return self._legacy_url(track_id)

    def _file_info_url(self, track_id: str) -> str | None:
        ts = int(time.time())

        quality = "hq"
        codecs = "mp3"
        transport = "raw"
        message = f"{ts}{track_id}{quality}{codecs}{transport}"
        digest = hmac.new(SIGN_KEY.encode(), message.encode(), hashlib.sha256).digest()
        sign = base64.b64encode(digest).decode()[:-1]

        try:
            response = self._session.get(
                f"{API}/get-file-info",
                params={
                    "ts": ts,
                    "trackId": track_id,
                    "quality": quality,
                    "codecs": codecs,
                    "transports": transport,
                    "sign": sign,
                },
                headers={"X-Yandex-Music-Client": DESKTOP_CLIENT},
                timeout=self.settings.timeout,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError):
            return None

        result = payload.get("result") if isinstance(payload, dict) else None
        if isinstance(result, dict) and isinstance(result.get("downloadInfo"), dict):
            payload = result
        info = (payload.get("downloadInfo") or {}) if isinstance(payload, dict) else {}

        if info.get("key"):
            return None
        codec = info.get("codec")
        if codec and codec != "mp3":
            return None
        urls = info.get("urls") or []
        return urls[0] if urls else None

    def _legacy_url(self, track_id: str) -> str:
        payload = self._get(f"/tracks/{track_id}/download-info")
        items = payload.get("result") or payload if isinstance(payload, dict) else payload
        if not isinstance(items, list) or not items:
            raise ProviderError("Яндекс Музыка: нет ссылки на скачивание")

        for item in items:
            if not isinstance(item, dict):
                continue
            info_url = item.get("downloadInfoUrl")
            if not info_url:
                continue
            try:
                response = self._session.get(info_url, timeout=self.settings.timeout)
                response.raise_for_status()
                xml = response.text
            except requests.RequestException:
                continue

            host, path = _xml_tag(xml, "host"), _xml_tag(xml, "path")
            ts, sign = _xml_tag(xml, "ts"), _xml_tag(xml, "s")
            if not path:
                continue

            if (
                "/rmusic/" in path
                or "U2FsdGVkX1" in path
                or "Salted__" in path
            ):
                raise ProviderError(
                    "Яндекс Музыка: файл защищён, расшифровка не выполняется"
                )
            signature = item.get("signature")
            if signature:
                key = hashlib.md5(signature.encode()).hexdigest()
                return f"https://storage.mds.yandex.net/get-mp3/{key}/{path.lstrip('/')}"
            if host and ts and sign:
                return f"https://{host}{path}?ts={ts}&sign={sign}"

        raise ProviderError("Яндекс Музыка: не удалось получить ссылку на MP3")

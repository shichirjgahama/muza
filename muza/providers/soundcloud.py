from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from urllib.parse import urlencode

import requests

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register
from ..soundcloud_client import ClientIdError, discover

logger = logging.getLogger(__name__)

API = "https://api-v2.soundcloud.com"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

TRACK_PATH = re.compile(
    r"(?:m\.)?soundcloud\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", re.IGNORECASE
)
SET_PATH = re.compile(
    r"(?:m\.)?soundcloud\.com/([A-Za-z0-9_.-]+)/sets/([A-Za-z0-9_.-]+)", re.IGNORECASE
)

RESERVED = {
    "sets",
    "likes",
    "tracks",
    "albums",
    "reposts",
    "popular-tracks",
    "followers",
    "following",
    "comments",
}
HYDRATE_BATCH = 50

BITRATE = re.compile(r"(\d+)k", re.IGNORECASE)
COVER_VARIANT = re.compile(
    r"-(?:large|t\d+x\d+|crop|tiny|mini|small|badge)(?=\.)", re.IGNORECASE
)
TITLE_SEPARATOR = re.compile(r"\s+-\s+")


@dataclass
class Resolved:

    kind: str
    tracks: list[Track] = field(default_factory=list)
    title: str | None = None
    total: int = 0
    next_offset: int = 0


def _cover(url: str | None) -> str | None:
    if not url:
        return None
    return COVER_VARIANT.sub("-t500x500", url)


def _cleanup_title(title: str, artist: str, album: str | None) -> str:

    parts = [part.strip() for part in TITLE_SEPARATOR.split(title)]
    if len(parts) < 2:
        return title
    ignored = {artist.casefold()}
    if album:
        ignored.add(album.casefold())
    kept: list[str] = []
    removed = False
    for part in parts:
        if part and part.casefold() in ignored:
            removed = True
        elif part:
            kept.append(part)
    return " - ".join(kept) if removed and kept else title


def _year(item: dict) -> int | None:
    value = item.get("release_date") or item.get("created_at")
    text = str(value or "")
    if len(text) >= 4 and text[:4].isdigit():
        return int(text[:4])
    return None


def parse_link(url: str) -> tuple[str, str] | None:

    text = (url or "").strip()
    if "soundcloud.com/" not in text.lower():
        return None

    playlist = SET_PATH.search(text)
    if playlist:
        owner, slug = playlist.groups()
        return "set", f"https://soundcloud.com/{owner}/sets/{slug}"

    track = TRACK_PATH.search(text)
    if not track:
        return None
    owner, slug = track.groups()
    if slug.lower() in RESERVED:
        return None
    return "track", f"https://soundcloud.com/{owner}/{slug}"


def _pick_transcoding(transcodings: list[dict]) -> dict | None:

    aac = [
        item
        for item in transcodings
        if isinstance(item, dict)
        and str(item.get("preset", "")).lower().startswith("aac")
        and item.get("url")
    ]
    if not aac:
        return None

    def bitrate(item: dict) -> int:
        match = BITRATE.search(str(item.get("preset", "")))
        return int(match.group(1)) if match else 0

    return max(aac, key=bitrate)


@register
class SoundCloudProvider(Provider):
    name = "soundcloud"
    title = "SoundCloud (AAC 160, без входа)"

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self._session = requests.Session()
        self._session.headers.update(
            {"User-Agent": USER_AGENT, "Accept": "application/json"}
        )
        self._client_id: str | None = None

    @property
    def client_id(self) -> str:
        if self._client_id is None:
            try:
                self._client_id = discover(
                    self._session,
                    timeout=self.settings.timeout,
                    override=self.settings.soundcloud_client_id or None,
                )
            except ClientIdError as exc:
                raise ProviderError(str(exc)) from exc
        return self._client_id

    def _json(self, path: str, params: dict | None = None):
        query = dict(params or {})
        query.setdefault("client_id", self.client_id)
        try:
            response = self._session.get(
                API + path, params=query, timeout=self.settings.timeout
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"SoundCloud {path}: {exc}") from exc

    def _get(self, path: str, params: dict | None = None) -> dict:
        payload = self._json(path, params)
        if not isinstance(payload, dict):
            raise ProviderError(f"SoundCloud {path}: неожиданный ответ")
        return payload

    def _stream_url(self, item: dict) -> str | None:
        if item.get("streamable") is False:
            return None
        if str(item.get("policy") or "").upper() == "BLOCK":
            return None

        media = item.get("media") if isinstance(item.get("media"), dict) else {}
        transcoding = _pick_transcoding(media.get("transcodings") or [])
        authorization = item.get("track_authorization")
        if transcoding is None or not authorization:
            return None

        base = str(transcoding["url"])
        separator = "&" if "?" in base else "?"
        query = urlencode(
            {"client_id": self.client_id, "track_authorization": authorization}
        )
        return f"{base}{separator}{query}"

    @staticmethod
    def _is_full(item: dict) -> bool:

        return bool(item.get("track_authorization")) and isinstance(
            item.get("media"), dict
        )

    def _hydrate(self, items: list[dict]) -> dict[str, dict]:

        ids = [
            str(item["id"])
            for item in items
            if item.get("id") and not self._is_full(item)
        ]
        result: dict[str, dict] = {}
        for start in range(0, len(ids), HYDRATE_BATCH):
            batch = ids[start : start + HYDRATE_BATCH]
            try:
                payload = self._json("/tracks", {"ids": ",".join(batch)})
            except ProviderError as exc:

                logger.warning(
                    "soundcloud hydration failed: batch=%d error=%s", len(batch), exc
                )
                continue
            values = (
                payload
                if isinstance(payload, list)
                else (payload.get("collection") or [] if isinstance(payload, dict) else [])
            )
            for item in values:
                if isinstance(item, dict) and item.get("id"):
                    result[str(item["id"])] = item
        return result

    def _to_track(self, item: dict) -> Track:
        user = item.get("user") if isinstance(item.get("user"), dict) else {}
        publisher = (
            item.get("publisher_metadata")
            if isinstance(item.get("publisher_metadata"), dict)
            else {}
        )
        artist = (
            publisher.get("artist")
            or user.get("username")
            or user.get("full_name")
            or item.get("username")
            or "Unknown artist"
        )
        album = publisher.get("album_title") or None
        title = publisher.get("release_title") or _cleanup_title(
            item.get("title") or "Без названия", artist, album
        )
        artwork = item.get("artwork_url") or user.get("avatar_url")
        duration = int(item.get("duration") or 0) // 1000
        track = Track(
            provider=self.name,
            provider_id=str(item.get("id") or ""),
            title=title,
            artists=[str(artist)],
            album=album,
            year=_year(item),
            duration=duration or None,
            cover_url=_cover(artwork),
            page_url=item.get("permalink_url"),
            ext="m4a",
        )
        track.stream_url = self._stream_url(item)
        track.is_hls = bool(track.stream_url)
        if not track.stream_url:
            logger.debug(
                "soundcloud track without stream: id=%s policy=%s streamable=%s",
                track.provider_id,
                item.get("policy"),
                item.get("streamable"),
            )
        return track

    def search(self, query: str, limit: int = 10) -> list[Track]:
        link = parse_link(query)
        if link is not None:
            if link[0] == "track":
                track = self.resolve(link[1])
                return [track] if track else []
            return self.resolve_collection(link[1], limit=limit).tracks

        payload = self._get(
            "/search/tracks",
            {"q": query, "limit": max(1, limit)},
        )
        tracks: list[Track] = []
        for item in payload.get("collection") or []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            tracks.append(self._to_track(item))
        logger.info(
            "soundcloud search: query=%r limit=%d results=%d", query, limit, len(tracks)
        )
        return tracks

    def resolve(self, url: str) -> Track | None:
        link = parse_link(url)
        if link is None or link[0] != "track":
            return None
        payload = self._get("/resolve", {"url": link[1]})
        if payload.get("kind") != "track" or not payload.get("id"):
            return None
        return self._to_track(payload)

    def resolve_collection(
        self, url: str, limit: int = 100, offset: int = 0
    ) -> Resolved:

        link = parse_link(url)
        if link is None:
            raise ProviderError(f"Это не ссылка SoundCloud: {url}")

        kind, target = link
        offset = max(0, offset)
        if kind == "track":
            track = self.resolve(target)
            if track is None:
                raise ProviderError("SoundCloud: трек не найден")
            return Resolved("track", [track], track.title, 1, 1)

        payload = self._get("/resolve", {"url": target})
        if payload.get("kind") != "playlist":
            raise ProviderError("SoundCloud: плейлист не найден")

        items = [
            item
            for item in payload.get("tracks") or []
            if isinstance(item, dict) and item.get("id")
        ]
        page = items[offset : offset + max(1, limit)]
        hydrated = self._hydrate(page)
        page = [hydrated.get(str(item.get("id")), item) for item in page]
        tracks = [self._to_track(item) for item in page]
        without_stream = sum(1 for track in tracks if not track.stream_url)
        logger.info(
            "soundcloud playlist resolved: title=%r total=%d page=%d hydrated=%d "
            "without_stream=%d",
            payload.get("title"),
            len(items),
            len(page),
            len(hydrated),
            without_stream,
        )
        return Resolved(
            "playlist",
            tracks,
            payload.get("title"),
            len(items),
            offset + len(page),
        )

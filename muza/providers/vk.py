from __future__ import annotations

from dataclasses import dataclass, field

import requests

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register
from ..vk_links import VkRef
from ..vk_links import parse as parse_link

API_URL = "https://api.vk.com/method/"


MAX_LIMIT = 300


PAGE_SIZE = 100


@dataclass
class Resolved:

    kind: str
    tracks: list[Track] = field(default_factory=list)
    title: str | None = None
    total: int = 0

    next_offset: int = 0


def _cover_url(album: dict) -> str | None:

    thumb = album.get("thumb")
    if not isinstance(thumb, dict):
        return None

    best: tuple[int, str] | None = None
    for key, value in thumb.items():
        if not (key.startswith("photo_") and isinstance(value, str) and value):
            continue
        try:
            size = int(key.split("_", 1)[1])
        except (IndexError, ValueError):
            continue
        if best is None or size > best[0]:
            best = (size, value)
    return best[1] if best else None


def _artists(item: dict) -> list[str]:

    names = [
        entry.get("name", "").strip()
        for entry in item.get("main_artists") or []
        if isinstance(entry, dict)
    ]
    names = [name for name in names if name]
    if names:
        return names

    artist = (item.get("artist") or "").strip()
    return [artist] if artist else []


@register
class VKProvider(Provider):
    name = "vk"
    title = "VK Музыка (свой токен)"

    @classmethod
    def is_available(cls, settings) -> tuple[bool, str]:
        if not settings.vk_token:
            return False, "не задан VK_TOKEN (см. docs/vk-research.md)"
        return True, ""

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self._session = requests.Session()
        self._session.headers["User-Agent"] = settings.vk_user_agent

    def _call(self, method: str, **params):
        payload = {
            "access_token": self.settings.vk_token,
            "v": self.settings.vk_api_version,
            **params,
        }
        try:
            response = self._session.get(
                f"{API_URL}{method}", params=payload, timeout=self.settings.timeout
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"VK {method}: сеть или ответ не JSON ({exc})") from exc

        if isinstance(data, dict) and "error" in data:
            error = data["error"]
            raise ProviderError(
                f"VK {method}: {error.get('error_msg')} "
                f"(код {error.get('error_code')})"
            )

        return data.get("response")

    def search(self, query: str, limit: int = 10) -> list[Track]:
        response = self._call(
            "audio.search",
            q=query,
            count=max(1, min(limit, MAX_LIMIT)),
            sort=0,
            autocomplete=1,
        )
        if isinstance(response, dict):
            items = response.get("items") or []
        else:
            items = response or []

        tracks = [self._to_track(item) for item in items if isinstance(item, dict)]

        return [track for track in tracks if track.stream_url]

    def _to_track(self, item: dict) -> Track:
        owner_id = item.get("owner_id")
        audio_id = item.get("id")
        album = item.get("album") if isinstance(item.get("album"), dict) else {}

        return Track(
            provider=self.name,
            provider_id=f"{owner_id}_{audio_id}",
            title=item.get("title") or "Без названия",
            artists=_artists(item),
            album=album.get("title") or None,
            duration=item.get("duration"),
            cover_url=_cover_url(album),
            stream_url=item.get("url"),
            page_url=f"https://vk.com/audio{owner_id}_{audio_id}",
            ext="mp3",
        )

    def resolve(self, url: str) -> Track | None:

        ref = parse_link(url)
        if ref is None or ref.kind != "track":
            return None
        return self.get_track(ref)

    def get_track(self, ref: VkRef) -> Track:

        response = self._call("audio.getById", audios=ref.audios_param)
        items = response if isinstance(response, list) else []
        if not items:
            raise ProviderError("VK: трек не найден, возможно, он удалён или закрыт")
        track = self._to_track(items[0])
        if not track.stream_url:
            raise ProviderError("VK: трек без ссылки на поток (платный или удалён)")
        return track

    def playlist_info(self, ref: VkRef) -> dict:
        params: dict = {"owner_id": ref.owner_id, "playlist_id": ref.item_id}
        if ref.access_key:
            params["access_key"] = ref.access_key
        response = self._call("audio.getPlaylistById", **params)
        return response if isinstance(response, dict) else {}

    def playlist_tracks(
        self, ref: VkRef, limit: int = 100, offset: int = 0
    ) -> tuple[list[Track], int, int]:

        params: dict = {"owner_id": ref.owner_id, "playlist_id": ref.item_id}
        if ref.access_key:
            params["access_key"] = ref.access_key
        return self._collect(
            lambda off, size: self._page("audio.get", off, size, **params),
            limit,
            offset,
        )

    def my_music(
        self, limit: int = 100, offset: int = 0
    ) -> tuple[list[Track], int, int]:

        return self._collect(lambda off, size: self._page("audio.get", off, size), limit, offset)

    def current_user_id(self) -> int | None:
        response = self._call("users.get")
        if isinstance(response, list) and response:
            try:
                return int(response[0].get("id") or 0) or None
            except (TypeError, ValueError):
                return None
        return None

    def playlists(self, owner_id: int, limit: int = 50, offset: int = 0) -> list[dict]:

        response = self._call(
            "audio.getPlaylists", owner_id=owner_id, count=limit, offset=offset
        )
        if isinstance(response, dict):
            return response.get("items") or []
        return response or []

    def _page(self, method: str, offset: int, count: int, **params):
        response = self._call(method, offset=offset, count=count, **params)
        if isinstance(response, dict):
            return response.get("items") or [], int(response.get("count") or 0)
        if isinstance(response, list):
            return response, len(response)
        return [], 0

    def _collect(
        self, fetch, limit: int, offset: int
    ) -> tuple[list[Track], int, int]:

        limit = max(1, limit)
        tracks: list[Track] = []
        total = 0
        current = max(0, offset)

        while len(tracks) < limit:
            size = min(PAGE_SIZE, limit - len(tracks))
            items, total = fetch(current, size)
            if not items:
                break
            tracks.extend(
                track
                for track in (self._to_track(item) for item in items)
                if track.stream_url
            )
            current += len(items)
            if current >= total:
                break

        return tracks, total, current

    def resolve_link(
        self, url: str, limit: int = 100, offset: int = 0
    ) -> Resolved:

        ref = parse_link(url)
        if ref is None:
            raise ProviderError(f"VK: не понимаю ссылку «{url}»")
        return self.resolve_ref(ref, limit=limit, offset=offset)

    def resolve_ref(self, ref: VkRef, limit: int = 100, offset: int = 0) -> Resolved:
        if ref.kind == "track":
            track = self.get_track(ref)
            return Resolved("track", [track], track.title, 1, 1)

        if ref.kind == "playlist":
            info = self.playlist_info(ref)
            tracks, total, next_offset = self.playlist_tracks(
                ref, limit=limit, offset=offset
            )
            return Resolved(
                "playlist", tracks, info.get("title"), total or len(tracks), next_offset
            )

        tracks, total, next_offset = self.my_music(limit=limit, offset=offset)
        return Resolved(
            "my", tracks, "Моя музыка", total or len(tracks), next_offset
        )

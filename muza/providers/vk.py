from __future__ import annotations

import requests

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register

API_URL = "https://api.vk.com/method/"


MAX_LIMIT = 300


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

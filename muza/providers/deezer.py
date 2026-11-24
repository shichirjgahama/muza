from __future__ import annotations

import requests

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register

SEARCH_URL = "https://api.deezer.com/search"


@register
class DeezerProvider(Provider):
    name = "deezer"
    title = "Deezer (30-сек. превью)"

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self._session = requests.Session()
        self._session.headers["User-Agent"] = "muza/0.1"

    def search(self, query: str, limit: int = 10) -> list[Track]:
        try:
            response = self._session.get(
                SEARCH_URL,
                params={"q": query, "limit": limit},
                timeout=self.settings.timeout,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"Deezer: ошибка поиска ({exc})") from exc

        if isinstance(payload, dict) and payload.get("error"):
            message = payload["error"].get("message", "неизвестная ошибка")
            raise ProviderError(f"Deezer: {message}")

        return [
            self._to_track(item)
            for item in payload.get("data", [])
            if item.get("preview")
        ]

    def _to_track(self, data: dict) -> Track:
        album = data.get("album") or {}
        artist = data.get("artist") or {}
        return Track(
            provider=self.name,
            provider_id=str(data.get("id", "")),
            title=data.get("title") or "Без названия",
            artists=[artist["name"]] if artist.get("name") else [],
            album=album.get("title") or None,
            duration=data.get("duration"),
            track_number=data.get("track_position"),
            cover_url=album.get("cover_xl") or album.get("cover_big"),
            stream_url=data.get("preview"),
            page_url=data.get("link"),
            ext="mp3",
        )

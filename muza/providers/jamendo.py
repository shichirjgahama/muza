from __future__ import annotations

import requests

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register

API_URL = "https://api.jamendo.com/v3.0/tracks/"


@register
class JamendoProvider(Provider):
    name = "jamendo"
    title = "Jamendo"

    @classmethod
    def is_available(cls, settings) -> tuple[bool, str]:
        if not settings.jamendo_client_id:
            return False, "не задан JAMENDO_CLIENT_ID (см. .env.example)"
        return True, ""

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self._session = requests.Session()
        self._session.headers["User-Agent"] = "muza/0.1"

    def search(self, query: str, limit: int = 10) -> list[Track]:
        params = {
            "client_id": self.settings.jamendo_client_id,
            "format": "json",
            "limit": limit,
            "search": query,
            "include": "musicinfo",
            "audioformat": "mp32",
        }
        try:
            response = self._session.get(
                API_URL, params=params, timeout=self.settings.timeout
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"Jamendo: ошибка поиска ({exc})") from exc

        return [self._to_track(item) for item in payload.get("results", [])]

    def _to_track(self, data: dict) -> Track:
        released = str(data.get("releasedate") or "")
        return Track(
            provider=self.name,
            provider_id=str(data.get("id", "")),
            title=data.get("name") or "Без названия",
            artists=[data["artist_name"]] if data.get("artist_name") else [],
            album=data.get("album_name") or None,
            duration=_as_int(data.get("duration")),
            year=_as_int(released[:4]),
            track_number=_as_int(data.get("track_number")),
            cover_url=data.get("image") or data.get("album_image"),
            stream_url=data.get("audio"),
            page_url=data.get("shareurl"),
            ext="mp3",
        )


def _as_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None

from __future__ import annotations

import requests

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register

DISCOVERY_URL = "https://api.audius.co"


@register
class AudiusProvider(Provider):
    name = "audius"
    title = "Audius"

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self._host: str | None = None
        self._session = requests.Session()
        self._session.headers["User-Agent"] = "muza/0.1"

    @property
    def host(self) -> str:

        if self._host is None:
            try:
                response = self._session.get(DISCOVERY_URL, timeout=self.settings.timeout)
                response.raise_for_status()
                hosts = response.json().get("data") or []
            except (requests.RequestException, ValueError) as exc:
                raise ProviderError(f"Audius: нет доступа к API ({exc})") from exc
            if not hosts:
                raise ProviderError("Audius: сервис не вернул ни одного хоста")
            self._host = str(hosts[0]).rstrip("/")
        return self._host

    def search(self, query: str, limit: int = 10) -> list[Track]:
        params = {
            "query": query,
            "app_name": self.settings.audius_app_name,
            "limit": limit,
        }
        try:
            response = self._session.get(
                f"{self.host}/v1/tracks/search",
                params=params,
                timeout=self.settings.timeout,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"Audius: ошибка поиска ({exc})") from exc

        return [self._to_track(item) for item in payload.get("data", [])]

    def _to_track(self, data: dict) -> Track:
        user = data.get("user") or {}
        artwork = data.get("artwork") or {}
        track_id = data.get("id", "")
        return Track(
            provider=self.name,
            provider_id=str(track_id),
            title=data.get("title") or "Без названия",
            artists=[user["name"]] if user.get("name") else [],
            album=data.get("album_backlink") or None,
            duration=data.get("duration"),
            cover_url=artwork.get("480x480") or artwork.get("150x150"),
            stream_url=(
                f"{self.host}/v1/tracks/{track_id}/stream"
                f"?app_name={self.settings.audius_app_name}"
            ),
            page_url=data.get("permalink"),
            ext="mp3",
        )

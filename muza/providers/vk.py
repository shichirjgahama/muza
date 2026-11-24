from __future__ import annotations

import requests

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register

API_URL = "https://api.vk.com/method/"
AUDIO_METHODS = (
    "audio.search",
    "audio.get",
    "audio.getById",
    "audio.getPopular",
    "catalog.getAudio",
)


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
            "audio.search", q=query, count=limit, sort=0, autocomplete=1
        )
        items = response.get("items", []) if isinstance(response, dict) else response or []
        tracks = [self._to_track(item) for item in items]
        return [track for track in tracks if track.stream_url]

    def _to_track(self, item: dict) -> Track:
        owner_id = item.get("owner_id")
        audio_id = item.get("id")
        album = item.get("album") if isinstance(item.get("album"), dict) else {}

        return Track(
            provider=self.name,
            provider_id=f"{owner_id}_{audio_id}",
            title=item.get("title") or "Без названия",
            artists=[item["artist"]] if item.get("artist") else [],
            album=album.get("title") or None,
            duration=item.get("duration"),
            stream_url=item.get("url"),
            page_url=f"https://vk.com/audio{owner_id}_{audio_id}",
            ext="mp3",
        )

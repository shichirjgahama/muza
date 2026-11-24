from __future__ import annotations

import os

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register

try:
    import yt_dlp
except ImportError:
    yt_dlp = None


def _enabled() -> bool:
    return os.getenv("MUZA_YOUTUBE_ENABLED", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


@register
class YouTubeProvider(Provider):
    name = "youtube"
    title = "YouTube (личный, opt-in)"

    @classmethod
    def is_available(cls, settings) -> tuple[bool, str]:
        if not _enabled():
            return False, "не включён: MUZA_YOUTUBE_ENABLED=1"
        if yt_dlp is None:
            return False, "нет yt-dlp: python -m pip install -e \".[youtube]\""
        return True, ""

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self.cookies = os.getenv("MUZA_YOUTUBE_COOKIES", "").strip()

    def _options(self) -> dict:
        options = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "skip_download": True,
            "socket_timeout": 20,
        }
        if self.cookies:
            options["cookiesfrombrowser"] = (self.cookies,)
        return options

    @staticmethod
    def _audio_url(entry: dict) -> str:
        formats = [
            item
            for item in entry.get("formats") or []
            if item.get("vcodec") == "none" and item.get("url")
        ]
        if formats:
            best = max(formats, key=lambda item: item.get("abr") or 0)
            return best["url"]
        return entry.get("url") or ""

    def search(self, query: str, limit: int = 10) -> list[Track]:
        if yt_dlp is None:
            raise ProviderError("yt-dlp не установлен")

        try:
            with yt_dlp.YoutubeDL(self._options()) as client:
                info = client.extract_info(
                    f"ytsearch{max(1, min(limit, 20))}:{query}", download=False
                )
        except Exception as exc:
            raise ProviderError(f"YouTube: не удалось найти ({exc})") from exc

        entries = (info or {}).get("entries") or []
        tracks: list[Track] = []
        for entry in entries:
            if not entry:
                continue
            url = self._audio_url(entry)
            if not url:
                continue
            video_id = entry.get("id") or ""
            uploader = entry.get("channel") or entry.get("uploader") or "Unknown artist"
            tracks.append(
                Track(
                    provider=self.name,
                    provider_id=video_id or url,
                    title=entry.get("title") or "Без названия",
                    artists=[uploader],
                    duration=entry.get("duration"),
                    cover_url=_thumbnail(entry),
                    stream_url=url,
                    page_url=f"https://www.youtube.com/watch?v={video_id}" if video_id else None,
                    ext="m4a",
                )
            )
        return tracks


def _thumbnail(entry: dict) -> str | None:
    for thumb in entry.get("thumbnails") or []:
        if isinstance(thumb, dict) and thumb.get("url"):
            return thumb["url"]
    return entry.get("thumbnail") or None

from __future__ import annotations

import hashlib
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FutureTimeoutError
from urllib.parse import quote

import requests

from ..core.models import Track
from ..core.provider import Provider, ProviderError, register

logger = logging.getLogger(__name__)

SEARCH_URL = "https://archive.org/advancedsearch.php"
METADATA_URL = "https://archive.org/metadata/{identifier}"


FORMAT_PRIORITY = {"mp3": 0, "ogg": 1, "opus": 2, "m4a": 3, "flac": 4}


@register
class ArchiveProvider(Provider):
    name = "archive"
    title = "Internet Archive"

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self._session = requests.Session()
        self._session.headers["User-Agent"] = "muza/0.1 (educational project)"

    def search(self, query: str, limit: int = 10) -> list[Track]:
        params = {
            "q": f"({query}) AND mediatype:(audio)",
            "fl[]": ["identifier", "title", "creator", "year", "date"],
            "rows": limit,
            "page": 1,
            "output": "json",
            "sort[]": "downloads desc",
        }
        try:
            response = self._session.get(
                SEARCH_URL, params=params, timeout=self.settings.timeout
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"Internet Archive: ошибка поиска ({exc})") from exc

        docs = (payload.get("response") or {}).get("docs") or []
        if not docs:
            return []

        workers = max(1, min(8, self.settings.workers, len(docs)))
        budget = max(1, min(self.settings.timeout, 15))
        per_request = max(1, min(self.settings.timeout, 8))
        deadline = time.monotonic() + budget
        tracks: list[Track] = []
        pool = ThreadPoolExecutor(
            max_workers=workers, thread_name_prefix="muza-archive"
        )
        try:
            futures = [
                pool.submit(self._resolve_item, doc, per_request) for doc in docs
            ]
            for future in as_completed(
                futures, timeout=max(0.1, deadline - time.monotonic())
            ):
                try:
                    track = future.result()
                except Exception as exc:
                    logger.warning("archive item failed: %s", exc)
                    continue
                if track is not None:
                    tracks.append(track)
        except FutureTimeoutError:
            pass
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        return tracks

    def _resolve_item(self, doc: dict, timeout: int | None = None) -> Track | None:

        identifier = doc.get("identifier")
        if not identifier:
            return None

        try:
            response = self._session.get(
                METADATA_URL.format(identifier=identifier),
                timeout=timeout or self.settings.timeout,
            )
            response.raise_for_status()
            meta = response.json()
        except (requests.RequestException, ValueError):
            return None

        best = self._pick_file(meta.get("files") or [])
        if best is None:
            return None

        name = best[0]
        ext = name.rsplit(".", 1)[-1].lower()
        title = meta.get("metadata", {}).get("title") or doc.get("title") or name

        return Track(
            provider=self.name,
            provider_id=hashlib.sha1(
                f"{identifier}/{name}".encode()
            ).hexdigest(),
            title=str(title),
            artists=_as_list(doc.get("creator")),
            album="Internet Archive",
            duration=_as_int(_file_value(meta, name, "length")),
            year=_as_int(str(doc.get("year") or "")[:4]),
            cover_url=None,
            stream_url=f"https://archive.org/download/{quote(identifier)}/{quote(name)}",
            page_url=f"https://archive.org/details/{identifier}",
            ext=ext if ext in FORMAT_PRIORITY else "mp3",
        )

    @staticmethod
    def _pick_file(files: list[dict]) -> tuple[str, str] | None:
        candidates: list[tuple[int, str, str]] = []
        for item in files:
            name = item.get("name") or ""
            if not name.lower().endswith((".mp3", ".ogg", ".opus", ".m4a", ".flac")):
                continue
            if item.get("private"):
                continue
            ext = name.rsplit(".", 1)[-1].lower()
            priority = FORMAT_PRIORITY.get(ext)
            if priority is None:
                continue
            candidates.append((priority, name, item.get("format") or ext))

        if not candidates:
            return None
        candidates.sort(key=lambda entry: entry[0])
        _, name, fmt = candidates[0]
        return name, fmt


def _file_value(meta: dict, filename: str, key: str) -> str | None:
    for item in meta.get("files") or []:
        if item.get("name") == filename:
            value = item.get(key)
            return str(value) if value is not None else None
    return None


def _as_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value if v]
    if isinstance(value, str) and value:
        return [value]
    return []


def _as_int(value) -> int | None:
    if value is None:
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None

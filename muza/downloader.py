from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

from .audio import hls
from .audio.mp4 import set_duration
from .audio.paths import build_path
from .audio.tags import TagWriteError, write_tags
from .config import Settings
from .core.models import DownloadResult, Track
from .errors import MuzaError, ValidationError
from .storage.db import History
from .validation import ensure_writable_dir, validate_track

CONTENT_TYPE_EXT = {
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/x-mpeg": "mp3",
    "audio/flac": "flac",
    "audio/x-flac": "flac",
    "audio/ogg": "ogg",
    "application/ogg": "ogg",
    "audio/opus": "opus",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "audio/aac": "m4a",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
}

CHUNK_SIZE = 64 * 1024
PERMANENT_CODES = {401, 403, 404, 410}
CONNECT_TIMEOUT = 10
RETRY_BASE_SECONDS = 2
RETRY_MAX_SECONDS = 10

logger = logging.getLogger(__name__)


class PermanentError(MuzaError):
    pass


def _ext_from_headers(headers: dict, fallback: str) -> str:
    content_type = (headers.get("Content-Type") or "").split(";")[0].strip().lower()
    return CONTENT_TYPE_EXT.get(content_type, fallback)


class Downloader:
    def __init__(self, settings: Settings, history: History) -> None:
        self.settings = settings
        self.history = history
        self._local = threading.local()

    @property
    def session(self) -> requests.Session:
        if not hasattr(self._local, "session"):
            session = requests.Session()
            session.headers["User-Agent"] = "muza/0.1"
            self._local.session = session
        return self._local.session

    def download(
        self,
        tracks: list[Track],
        out_dir: Path | None = None,
        force: bool = False,
        on_start: Callable[[Track], None] | None = None,
        on_done: Callable[[DownloadResult], None] | None = None,
        on_progress: Callable[[Track, int, int], None] | None = None,
    ) -> list[DownloadResult]:
        root = ensure_writable_dir(Path(out_dir) if out_dir else self.settings.music_dir)
        pending, by_key = self._prepare(tracks, force, on_done)

        if pending:
            workers = max(1, self.settings.workers)
            logger.info(
                "queue started: total=%d pending=%d workers=%d root=%s force=%s",
                len(tracks),
                len(pending),
                workers,
                root,
                force,
            )
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {}
                for track in pending:
                    if on_start:
                        on_start(track)
                    futures[
                        pool.submit(self._with_retries, track, root, force, on_progress)
                    ] = track

                for future in as_completed(futures):
                    result = future.result()
                    by_key[result.track.key] = result
                    if on_done:
                        on_done(result)

        final = self._collect_results(tracks, by_key, on_done)

        logger.info(
            "queue finished: total=%d saved=%d exists=%d failed=%d",
            len(final),
            sum(1 for item in final if item.status == "saved"),
            sum(1 for item in final if item.status == "exists"),
            sum(1 for item in final if item.status == "failed"),
        )
        return final

    def _prepare(
        self,
        tracks: list[Track],
        force: bool,
        on_done: Callable[[DownloadResult], None] | None,
    ) -> tuple[list[Track], dict[str, DownloadResult]]:
        by_key: dict[str, DownloadResult] = {}
        pending: list[Track] = []
        seen: set[str] = set()

        for track in tracks:
            key = track.key
            if key in seen:
                continue
            seen.add(key)
            try:
                validate_track(track)
            except ValidationError as exc:
                logger.warning(
                    "track rejected: provider=%s id=%s error=%s",
                    track.provider,
                    track.provider_id,
                    exc,
                )
                result = DownloadResult(track, "failed", error=exc.user_text())
                by_key[key] = result
                if on_done:
                    on_done(result)
                continue
            if not force and self.history.is_done(track):
                row = self.history.get(track)
                result = DownloadResult(track, "exists", Path(row["path"]))
                by_key[key] = result
                if on_done:
                    on_done(result)
                continue
            pending.append(track)

        return pending, by_key

    @staticmethod
    def _collect_results(
        tracks: list[Track],
        by_key: dict[str, DownloadResult],
        on_done: Callable[[DownloadResult], None] | None,
    ) -> list[DownloadResult]:
        final: list[DownloadResult] = []
        emitted: set[str] = set()
        for track in tracks:
            base = by_key.get(track.key)
            if base is None:
                continue
            if track.key not in emitted:
                emitted.add(track.key)
                final.append(base)
                continue
            duplicate = DownloadResult(track, base.status, base.path, base.error)
            final.append(duplicate)
            if on_done:
                on_done(duplicate)
        return final

    def _with_retries(
        self,
        track: Track,
        root: Path,
        force: bool,
        on_progress: Callable[[Track, int, int], None] | None = None,
    ) -> DownloadResult:
        attempts = max(1, self.settings.retries)
        last_error = "неизвестная ошибка"

        for attempt in range(1, attempts + 1):
            try:
                return self._attempt(track, root, force, on_progress)
            except PermanentError as exc:
                last_error = str(exc)
                logger.warning(
                    "download rejected: provider=%s id=%s error=%s",
                    track.provider,
                    track.provider_id,
                    last_error,
                )
                break
            except Exception as exc:
                last_error = str(exc)
                logger.warning(
                    "download attempt failed: provider=%s id=%s attempt=%d/%d error=%s",
                    track.provider,
                    track.provider_id,
                    attempt,
                    attempts,
                    last_error,
                )
                if attempt < attempts:
                    time.sleep(min(RETRY_BASE_SECONDS**attempt, RETRY_MAX_SECONDS))

        logger.error(
            "download failed: provider=%s id=%s error=%s",
            track.provider,
            track.provider_id,
            last_error,
        )
        self.history.mark(track, "failed", error=last_error)
        return DownloadResult(track, "failed", error=last_error)

    def _attempt(
        self,
        track: Track,
        root: Path,
        force: bool,
        on_progress: Callable[[Track, int, int], None] | None = None,
    ) -> DownloadResult:
        if not track.stream_url:
            raise PermanentError("провайдер не вернул ссылку на поток")

        if track.is_hls or hls.is_hls(track.stream_url):
            return self._attempt_hls(track, root, force)

        try:
            response = self.session.get(
                track.stream_url, stream=True, timeout=(CONNECT_TIMEOUT, self.settings.timeout)
            )
        except requests.RequestException as exc:
            raise RuntimeError(f"сетевая ошибка: {exc}") from exc

        with response:
            if response.status_code in PERMANENT_CODES:
                raise PermanentError(f"HTTP {response.status_code}: трек недоступен")
            try:
                response.raise_for_status()
            except requests.HTTPError as exc:
                raise RuntimeError(f"HTTP {response.status_code}") from exc

            ext = _ext_from_headers(response.headers, track.ext)
            path = build_path(root, track, self.settings.template, ext)
            try:
                total = int(response.headers.get("Content-Length") or 0)
            except (TypeError, ValueError):
                total = 0
            downloaded = 0

            if path.exists() and not force:
                logger.debug("file already exists: path=%s", path)
                self.history.mark(track, "done", path)
                return DownloadResult(track, "exists", path)

            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_name(f"{path.name}.part")

            try:
                with open(temp, "wb") as handle:
                    for chunk in response.iter_content(CHUNK_SIZE):
                        if chunk:
                            handle.write(chunk)
                            downloaded += len(chunk)
                            if on_progress is not None and total:
                                on_progress(track, min(downloaded, total), total)
            except requests.RequestException as exc:
                temp.unlink(missing_ok=True)
                raise RuntimeError(f"обрыв загрузки: {exc}") from exc

            if temp.stat().st_size == 0:
                temp.unlink(missing_ok=True)
                raise RuntimeError("сервер вернул пустой файл")

            temp.replace(path)

        cover = self._fetch_cover(track.cover_url)
        try:
            write_tags(path, track, cover)
        except TagWriteError as exc:

            logger.warning("tags not written: path=%s error=%s", path, exc)

        logger.info(
            "track saved: provider=%s id=%s bytes=%d path=%s",
            track.provider,
            track.provider_id,
            path.stat().st_size,
            path,
        )
        self.history.mark(track, "done", path)
        return DownloadResult(track, "saved", path)

    def _attempt_hls(self, track: Track, root: Path, force: bool) -> DownloadResult:

        playlist = hls.load(track.stream_url, self.session, self.settings.timeout)
        ext = playlist.extension
        path = build_path(root, track, self.settings.template, ext)

        if path.exists() and not force:
            logger.debug("file already exists: path=%s", path)
            self.history.mark(track, "done", path)
            return DownloadResult(track, "exists", path)

        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.name}.part")
        logger.debug(
            "hls download: segments=%d fmp4=%s path=%s",
            len(playlist.segments),
            playlist.is_fmp4,
            path,
        )
        try:
            hls.download(playlist, temp, self.session, self.settings.timeout)
        except Exception:
            temp.unlink(missing_ok=True)
            raise

        if temp.stat().st_size == 0:
            temp.unlink(missing_ok=True)
            raise RuntimeError("HLS: не удалось получить ни одного сегмента")

        if playlist.is_fmp4 and track.duration:
            set_duration(temp, track.duration)

        temp.replace(path)

        if path.suffix.lower() in {".mp3", ".flac", ".m4a", ".ogg", ".opus"}:
            cover = self._fetch_cover(track.cover_url)
            try:
                write_tags(path, track, cover)
            except TagWriteError as exc:
                logger.warning("tags not written: path=%s error=%s", path, exc)

        logger.info(
            "track saved: provider=%s id=%s bytes=%d path=%s",
            track.provider,
            track.provider_id,
            path.stat().st_size,
            path,
        )
        self.history.mark(track, "done", path)
        return DownloadResult(track, "saved", path)

    def _fetch_cover(self, url: str | None) -> bytes | None:
        if not url:
            return None
        try:
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            if len(response.content) > 10 * 1024 * 1024:
                return None
            return response.content
        except requests.RequestException:
            return None

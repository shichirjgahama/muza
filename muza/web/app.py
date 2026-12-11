from __future__ import annotations

import logging
import threading
import time
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..config import Settings
from ..core.models import Track
from ..core.provider import ProviderError, search_many
from ..downloader import Downloader
from ..errors import AccessError, MuzaError, NotFoundError, ValidationError
from ..logging_setup import setup_logging
from ..probe import run_checks
from ..providers import available_providers, create_provider
from ..providers.soundcloud import parse_link as parse_soundcloud_link
from ..providers.yandex import parse_link as parse_yandex_link
from ..storage.db import History
from ..validation import (
    require_int,
    require_text,
    validate_link,
    validate_search,
    validate_track,
)
from ..vk_links import parse as parse_link
from ..vk_token import VkTokenError
from ..vk_token import parse as parse_vk_token
from ..yandex_token import YandexTokenError
from ..yandex_token import parse as parse_yandex_token

STATIC_DIR = Path(__file__).parent / "static"


MAX_RESOLVE = 500
MAX_SEARCH_LIMIT = 50
LINK_RESOLVE_LIMIT = 100

logger = logging.getLogger(__name__)


def _http_error(exc: MuzaError) -> HTTPException:

    if isinstance(exc, ValidationError):
        status = 400
    elif isinstance(exc, NotFoundError):
        status = 404
    elif isinstance(exc, AccessError):
        status = 403
    else:
        status = 400
    logger.warning(
        "request rejected: type=%s message=%s", type(exc).__name__, exc.user_text()
    )
    return HTTPException(status_code=status, detail=exc.user_text())


@dataclass
class JobItem:
    key: str
    provider: str
    artist: str
    title: str
    status: str = "pending"
    path: str | None = None
    error: str | None = None

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "provider": self.provider,
            "artist": self.artist,
            "title": self.title,
            "status": self.status,
            "path": self.path,
            "error": self.error,
        }


@dataclass
class Job:
    id: str
    items: list[JobItem]
    created_at: float = field(default_factory=time.time)
    finished: bool = False


class State:

    def __init__(self) -> None:
        self.settings = Settings()
        self.started_at = datetime.now()
        self.lock = threading.Lock()
        self.tracks: dict[str, Track] = {}
        self.jobs: dict[str, Job] = {}
        self.token_override: str | None = None
        self.yandex_token_override: str | None = None

    def effective_settings(self) -> Settings:
        settings = self.settings
        if self.token_override:
            settings = replace(settings, vk_token=self.token_override)
        if self.yandex_token_override:
            settings = replace(settings, yandex_token=self.yandex_token_override)
        return settings


class DownloadRequest(BaseModel):
    keys: list[str]
    force: bool = False
    out: str | None = None


class TokenRequest(BaseModel):
    token: str


def _resolve_out_dir(out: str | None, music_dir: Path) -> Path | None:

    if not out:
        return None
    base = music_dir.expanduser().resolve()
    try:
        target = Path(out).expanduser().resolve()
        target.relative_to(base)
    except (OSError, ValueError):
        raise ValidationError(
            f"Каталог выгрузки должен находиться внутри {base}"
        ) from None
    return target


def _track_json(track: Track) -> dict:

    return {
        **track.to_dict(),
        "key": track.key,
        "artist": track.artist,
        "duration_str": track.duration_str,
    }


def _run_job(
    state: State,
    job: Job,
    tracks: list[Track],
    out_dir: Path | None,
    force: bool,
) -> None:
    settings = state.effective_settings()
    logger.info("web download started: job=%s tracks=%d", job.id, len(tracks))
    history = History(settings.db_path)
    downloader = Downloader(settings, history)
    items = {item.key: item for item in job.items}

    def on_start(track: Track) -> None:
        with state.lock:
            item = items.get(track.key)
            if item is not None:
                item.status = "running"

    def on_done(result) -> None:
        with state.lock:
            item = items.get(result.track.key)
            if item is not None:
                item.status = result.status
                item.path = str(result.path) if result.path else None
                item.error = result.error

    try:
        downloader.download(
            tracks, out_dir=out_dir, force=force, on_start=on_start, on_done=on_done
        )
    except Exception as exc:
        logger.exception("web download failed: job=%s", job.id)
        with state.lock:
            for item in job.items:
                if item.status in {"pending", "running"}:
                    item.status = "failed"
                    item.error = str(exc)
    finally:
        history.close()
        with state.lock:
            job.finished = True
        failed = sum(1 for item in job.items if item.status == "failed")
        logger.info(
            "web download finished: job=%s total=%d failed=%d",
            job.id,
            len(job.items),
            failed,
        )


def create_app() -> FastAPI:
    app = FastAPI(title="muza", description="Панель тестирования провайдеров")
    state = State()
    setup_logging(state.settings, component="web")
    logger.info("web panel created: music_dir=%s", state.settings.music_dir)

    _register_routes(app, state)
    return app


def _register_routes(app: FastAPI, state: State) -> None:

    @app.exception_handler(MuzaError)
    def handle_muza_error(_request: Request, exc: MuzaError) -> JSONResponse:
        error = _http_error(exc)
        return JSONResponse(
            status_code=error.status_code, content={"detail": error.detail}
        )

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/providers")
    def list_providers() -> dict:
        settings = state.effective_settings()
        items = []
        for name, cls in sorted(available_providers().items()):
            ok, reason = cls.is_available(settings)
            items.append(
                {
                    "name": name,
                    "title": cls.title,
                    "configured": ok,
                    "status": "configured" if ok else "needs_config",
                    "reason": reason,
                }
            )
        return {
            "providers": items,
            "has_token": bool(settings.vk_token),
            "has_yandex_token": bool(settings.yandex_token),
        }

    @app.get("/api/settings")
    def settings_info() -> dict:
        settings = state.effective_settings()
        return {
            "music_dir": str(settings.music_dir),
            "template": settings.template,
            "workers": settings.workers,
            "has_token": bool(settings.vk_token),
            "has_yandex_token": bool(settings.yandex_token),
            "api_version": settings.vk_api_version,

            "started_at": state.started_at.isoformat(timespec="seconds"),
        }

    def resolve_response(url: str, limit: int, offset: int) -> dict:

        url = validate_link(url)
        limit = require_int(limit, "Лимит", minimum=1, maximum=MAX_RESOLVE)
        offset = require_int(offset, "Смещение", minimum=0, maximum=100_000)
        settings = state.effective_settings()
        if parse_soundcloud_link(url) is not None:
            provider = create_provider("soundcloud", settings)
            resolved = provider.resolve_collection(url, limit=limit, offset=offset)
        elif parse_yandex_link(url) is not None:
            provider = create_provider("yandex", settings)
            resolved = provider.resolve_collection(url, limit=limit, offset=offset)
        else:
            provider = create_provider("vk", settings)
            ref = parse_link(url)
            if ref is None:
                raise ProviderError(f"Это не похоже на ссылку VK: {url}")
            resolved = provider.resolve_ref(ref, limit=limit, offset=offset)

        with state.lock:
            for track in resolved.tracks:
                state.tracks[track.key] = track

        logger.info(
            "link resolved: kind=%s title=%r total=%d page=%d",
            resolved.kind,
            resolved.title,
            resolved.total,
            len(resolved.tracks),
        )
        return {
            "kind": resolved.kind,
            "title": resolved.title,
            "total": resolved.total,
            "next_offset": resolved.next_offset,
            "tracks": [_track_json(track) for track in resolved.tracks],
            "errors": [],
        }

    def resolve_link_query(text: str, names: list[str], limit: int) -> dict | None:

        parsers = (
            ("soundcloud", parse_soundcloud_link),
            ("yandex", parse_yandex_link),
            ("vk", parse_link),
        )
        for name, parser in parsers:
            if name not in names or parser(text) is None:
                continue
            try:
                return resolve_response(text, max(limit, LINK_RESOLVE_LIMIT), 0)
            except ProviderError as exc:
                return {"tracks": [], "errors": [str(exc)]}
        return None

    @app.get("/api/resolve")
    def resolve(url: str, limit: int = 100, offset: int = 0) -> dict:
        try:
            return resolve_response(url, limit, offset)
        except MuzaError as exc:
            raise _http_error(exc) from exc

    @app.get("/api/my-music")
    def my_music(limit: int = 50, offset: int = 0) -> dict:
        try:
            return resolve_response("https://vk.com/audio", limit, offset)
        except MuzaError as exc:
            raise _http_error(exc) from exc

    @app.get("/api/search")
    def do_search(q: str, providers: str = "", limit: int = 10) -> dict:
        q, limit = validate_search(q, limit)
        settings = state.effective_settings()
        names = [name.strip() for name in providers.split(",") if name.strip()]
        if not names:
            names = sorted(available_providers())

        limit = max(1, min(limit, MAX_SEARCH_LIMIT))

        resolved = resolve_link_query(q, names, limit)
        if resolved is not None:
            return resolved

        found, errors = search_many(settings, names, q, limit)

        with state.lock:
            for track in found:
                state.tracks[track.key] = track

        logger.info(
            "web search: query=%r providers=%s results=%d errors=%d",
            q,
            ",".join(names),
            len(found),
            len(errors),
        )
        return {
            "tracks": [_track_json(track) for track in found],
            "errors": errors,
        }

    @app.post("/api/download")
    def start_download(request: DownloadRequest) -> dict:
        with state.lock:
            tracks = [state.tracks[key] for key in request.keys if key in state.tracks]

        if not tracks:
            raise HTTPException(status_code=400, detail="Ни один трек не найден")
        try:
            for track in tracks:
                validate_track(track)
        except MuzaError as exc:
            raise _http_error(exc) from exc

        try:
            out_dir = _resolve_out_dir(
                request.out, state.effective_settings().music_dir
            )
        except MuzaError as exc:
            raise _http_error(exc) from exc

        job = Job(
            id=uuid.uuid4().hex[:12],
            items=[
                JobItem(
                    key=track.key,
                    provider=track.provider,
                    artist=track.artist,
                    title=track.title,
                )
                for track in tracks
            ],
        )
        with state.lock:
            state.jobs[job.id] = job

        logger.info(
            "web download requested: job=%s tracks=%d force=%s out=%s",
            job.id,
            len(tracks),
            request.force,
            request.out,
        )
        threading.Thread(
            target=_run_job,
            args=(state, job, tracks, out_dir, request.force),
            daemon=True,
        ).start()

        return {"job": job.id, "total": len(tracks)}

    @app.get("/api/job/{job_id}")
    def get_job(job_id: str) -> dict:
        with state.lock:
            job = state.jobs.get(job_id)
            if job is None:
                raise HTTPException(status_code=404, detail="Задача не найдена")
            return {
                "id": job.id,
                "finished": job.finished,
                "items": [item.to_dict() for item in job.items],
            }

    @app.get("/api/history")
    def get_history(limit: int = 30) -> dict:
        limit = require_int(limit, "Лимит", minimum=1, maximum=200)
        settings = state.effective_settings()
        history = History(settings.db_path)
        try:
            rows = history.recent(max(1, min(limit, 200)))
            stats = history.stats()
        finally:
            history.close()
        return {"items": [dict(row) for row in rows], "stats": stats}

    @app.get("/api/probe")
    def probe() -> dict:
        settings = state.effective_settings()
        if not settings.vk_token:
            raise HTTPException(
                status_code=400,
                detail="VK_TOKEN не задан: впишите токен в поле или в .env",
            )
        results = run_checks(settings)
        return {
            "results": [
                {"method": item.method, "ok": item.ok, "detail": item.detail}
                for item in results
            ]
        }

    @app.post("/api/token")
    def set_token(request: TokenRequest) -> dict:
        value = require_text(request.token, "Токен", max_length=2000)
        try:
            token = parse_vk_token(value)
        except VkTokenError as exc:
            raise _http_error(exc) from exc

        state.token_override = token.value or None
        return {
            "has_token": bool(token.value),
            "validated": False,
            "user_id": token.user_id,
            "lifetime": token.lifetime,
        }

    @app.post("/api/yandex-token")
    def set_yandex_token(request: TokenRequest) -> dict:
        value = require_text(request.token, "Токен", max_length=2000)
        try:
            token = parse_yandex_token(value)
        except YandexTokenError as exc:
            raise _http_error(exc) from exc

        state.yandex_token_override = token.value or None
        return {
            "has_token": bool(token.value),
            "validated": False,
            "lifetime": token.lifetime,
        }

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field, replace
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .. import providers
from ..config import Settings
from ..core.models import Track
from ..core.provider import ProviderError, available_providers, create_provider
from ..downloader import Downloader
from ..probe import run_checks
from ..storage.db import History
from ..vk_token import VkTokenError, parse as parse_vk_token

STATIC_DIR = Path(__file__).parent / "static"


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
        self.lock = threading.Lock()
        self.tracks: dict[str, Track] = {}
        self.jobs: dict[str, Job] = {}
        self.token_override: str | None = None

    def effective_settings(self) -> Settings:
        if self.token_override:
            return replace(self.settings, vk_token=self.token_override)
        return self.settings


class DownloadRequest(BaseModel):
    keys: list[str]
    force: bool = False
    out: str | None = None


class TokenRequest(BaseModel):
    token: str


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
        with state.lock:
            for item in job.items:
                if item.status in {"pending", "running"}:
                    item.status = "failed"
                    item.error = str(exc)
    finally:
        history.close()
        with state.lock:
            job.finished = True


def create_app() -> FastAPI:
    app = FastAPI(title="muza", description="Панель тестирования провайдеров")
    state = State()

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/providers")
    def list_providers() -> dict:
        settings = state.effective_settings()
        providers = []
        for name, cls in sorted(available_providers().items()):
            ok, reason = cls.is_available(settings)
            providers.append(
                {"name": name, "title": cls.title, "available": ok, "reason": reason}
            )
        return {"providers": providers, "has_token": bool(settings.vk_token)}

    @app.get("/api/settings")
    def settings_info() -> dict:
        settings = state.effective_settings()
        return {
            "music_dir": str(settings.music_dir),
            "template": settings.template,
            "workers": settings.workers,
            "has_token": bool(settings.vk_token),
            "api_version": settings.vk_api_version,
        }

    @app.get("/api/search")
    def do_search(q: str, providers: str = "", limit: int = 10) -> dict:
        settings = state.effective_settings()
        names = [name.strip() for name in providers.split(",") if name.strip()]
        if not names:
            names = sorted(available_providers())

        limit = max(1, min(limit, 50))
        found: list[Track] = []
        errors: list[str] = []

        for name in names:
            try:
                provider = create_provider(name, settings)
                found.extend(provider.search(q, limit=limit))
            except ProviderError as exc:
                errors.append(str(exc))
            except Exception as exc:
                errors.append(f"{name}: {type(exc).__name__}: {exc}")

        with state.lock:
            for track in found:
                state.tracks[track.key] = track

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

        out_dir = Path(request.out) if request.out else None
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
        try:
            token = parse_vk_token(request.token)
        except VkTokenError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        state.token_override = token.value or None
        return {
            "has_token": bool(token.value),
            "user_id": token.user_id,
            "lifetime": token.lifetime,
        }

    return app

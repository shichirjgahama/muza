from __future__ import annotations

from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import TYPE_CHECKING

from ..errors import ProviderError
from .models import Track

if TYPE_CHECKING:
    from ..config import Settings

_REGISTRY: dict[str, type[Provider]] = {}


class Provider(ABC):

    name: str = ""
    title: str = ""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @classmethod
    def is_available(cls, settings: Settings) -> tuple[bool, str]:

        return True, ""

    @abstractmethod
    def search(self, query: str, limit: int = 10) -> list[Track]:
        pass

    def resolve(self, url: str) -> Track | None:

        return None


def register(cls: type[Provider]) -> type[Provider]:
    if not cls.name:
        raise ValueError(f"У провайдера {cls!r} не задано имя")
    _REGISTRY[cls.name] = cls
    return cls


def available_providers() -> dict[str, type[Provider]]:
    return dict(_REGISTRY)


def create_provider(name: str, settings: Settings) -> Provider:
    cls = _REGISTRY.get(name)
    if cls is None:
        known = ", ".join(sorted(_REGISTRY)) or "нет"
        raise ProviderError(f"Неизвестный провайдер «{name}». Доступны: {known}")
    ok, reason = cls.is_available(settings)
    if not ok:
        raise ProviderError(f"Провайдер «{name}» недоступен: {reason}")
    return cls(settings)


def search_many(
    settings: Settings,
    names: list[str],
    query: str,
    limit: int,
) -> tuple[list[Track], list[str]]:
    """Ищет параллельно и возвращает треки и тексты ошибок по источникам."""

    if not names:
        return [], []

    def run(name: str) -> list[Track]:
        return create_provider(name, settings).search(query, limit=limit)

    tracks: list[Track] = []
    errors: list[str] = []
    workers = max(1, min(settings.workers, len(names)))
    timeout = settings.timeout + 5

    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="muza-search") as pool:
        futures = [(name, pool.submit(run, name)) for name in names]
        for name, future in futures:
            try:
                tracks.extend(future.result(timeout=timeout))
            except FutureTimeoutError:
                errors.append(f"{name}: превышено время ожидания ({timeout} с)")
            except ProviderError as exc:
                errors.append(str(exc))
            except Exception as exc:
                errors.append(f"{name}: {type(exc).__name__}: {exc}")

    return tracks, errors

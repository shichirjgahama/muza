from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from .models import Track

if TYPE_CHECKING:
    from ..config import Settings

_REGISTRY: dict[str, type["Provider"]] = {}


class ProviderError(RuntimeError):
    pass


class Provider(ABC):

    name: str = ""
    title: str = ""

    def __init__(self, settings: "Settings") -> None:
        self.settings = settings

    @classmethod
    def is_available(cls, settings: "Settings") -> tuple[bool, str]:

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


def create_provider(name: str, settings: "Settings") -> Provider:
    cls = _REGISTRY.get(name)
    if cls is None:
        known = ", ".join(sorted(_REGISTRY)) or "нет"
        raise ProviderError(f"Неизвестный провайдер «{name}». Доступны: {known}")
    ok, reason = cls.is_available(settings)
    if not ok:
        raise ProviderError(f"Провайдер «{name}» недоступен: {reason}")
    return cls(settings)

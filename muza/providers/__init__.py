from ..core.provider import available_providers, create_provider
from . import (
    archive,
    audius,
    deezer,
    jamendo,
    soundcloud,
    vk,
    yandex,
    youtube,
)

__all__ = [
    "archive",
    "audius",
    "deezer",
    "jamendo",
    "soundcloud",
    "vk",
    "yandex",
    "youtube",
    "available_providers",
    "create_provider",
]

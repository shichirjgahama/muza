from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args, **_kwargs) -> bool:
        return False

from .vk_token import parse_safe as parse_vk_token
from .yandex_token import parse_safe as parse_yandex_token

load_dotenv()

APP_DIR = Path(os.getenv("MUZA_HOME") or Path.home() / ".muza")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class Settings:

    music_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("MUZA_MUSIC_DIR") or Path.home() / "Music" / "muza"
        )
    )
    template: str = field(
        default_factory=lambda: os.getenv(
            "MUZA_TEMPLATE", "{artist}/{album}/{track:02d} - {title}"
        )
    )
    workers: int = field(default_factory=lambda: _int("MUZA_WORKERS", 4))
    retries: int = field(default_factory=lambda: _int("MUZA_RETRIES", 3))
    timeout: int = field(default_factory=lambda: _int("MUZA_TIMEOUT", 30))
    db_path: Path = field(
        default_factory=lambda: Path(os.getenv("MUZA_DB") or APP_DIR / "muza.db")
    )
    audius_app_name: str = field(
        default_factory=lambda: os.getenv("AUDIUS_APP_NAME", "muza")
    )
    jamendo_client_id: str = field(
        default_factory=lambda: os.getenv("JAMENDO_CLIENT_ID", "")
    )

    vk_token: str = field(
        default_factory=lambda: parse_vk_token(os.getenv("VK_TOKEN")).value
    )
    vk_user_agent: str = field(
        default_factory=lambda: os.getenv(
            "VK_USER_AGENT",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        )
    )
    vk_api_version: str = field(
        default_factory=lambda: os.getenv("VK_API_VERSION", "5.131")
    )

    yandex_token: str = field(
        default_factory=lambda: parse_yandex_token(os.getenv("YANDEX_TOKEN")).value
    )

    soundcloud_client_id: str = field(
        default_factory=lambda: os.getenv("MUZA_SOUNDCLOUD_CLIENT_ID", "").strip()
    )

    log_dir: Path = field(
        default_factory=lambda: Path(os.getenv("MUZA_LOG_DIR") or APP_DIR / "logs")
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("MUZA_LOG_LEVEL", "INFO").upper()
    )

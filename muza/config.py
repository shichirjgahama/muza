from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args, **_kwargs) -> bool:
        return False

from .errors import ValidationError
from .vk_token import parse_safe as parse_vk_token
from .yandex_token import parse_safe as parse_yandex_token

load_dotenv()

APP_DIR = Path(os.getenv("MUZA_HOME") or Path.home() / ".muza")
DESKTOP_SETTINGS = APP_DIR / "desktop.json"


def load_desktop_settings() -> dict:
    try:
        data = json.loads(DESKTOP_SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def apply_desktop_settings() -> None:
    data = load_desktop_settings()
    mapping = {
        "vk_token": "VK_TOKEN",
        "yandex_token": "YANDEX_TOKEN",
        "music_dir": "MUZA_MUSIC_DIR",
    }
    for key, name in mapping.items():
        value = str(data.get(key) or "").strip()
        if value and not os.getenv(name):
            os.environ[name] = value


def save_desktop_settings(**values: str) -> None:
    data = load_desktop_settings()
    for key, value in values.items():
        data[key] = str(value).strip()
    APP_DIR.mkdir(parents=True, exist_ok=True)
    DESKTOP_SETTINGS.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    try:
        os.chmod(DESKTOP_SETTINGS, 0o600)
    except OSError:
        pass


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise ValidationError(
            f"Переменная {name} должна быть целым числом, получено: {raw!r}"
        ) from None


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

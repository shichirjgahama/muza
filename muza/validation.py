from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import urlparse

from .core.models import Track
from .errors import AccessError, StorageError, ValidationError

URL_SCHEMES = {"http", "https"}
TRACK_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
MAX_QUERY = 200
MAX_URL = 2048
MAX_TITLE = 300
MAX_DAILY_SECONDS = 24 * 60 * 60


def require_text(
    value: object,
    field: str,
    *,
    min_length: int = 1,
    max_length: int = 200,
) -> str:

    if value is None:
        raise ValidationError(f"Поле «{field}» обязательно")
    text = str(value).strip()
    if len(text) < min_length:
        raise ValidationError(f"Поле «{field}» не может быть пустым")
    if len(text) > max_length:
        raise ValidationError(
            f"Поле «{field}» слишком длинное, максимум {max_length} символов"
        )
    return text


def require_int(
    value: object,
    field: str,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:

    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"Поле «{field}» должно быть целым числом")
    if minimum is not None and value < minimum:
        raise ValidationError(f"Поле «{field}» должно быть не меньше {minimum}")
    if maximum is not None and value > maximum:
        raise ValidationError(f"Поле «{field}» должно быть не больше {maximum}")
    return value


def require_url(value: object, field: str = "Ссылка") -> str:

    text = require_text(value, field, max_length=MAX_URL)
    parsed = urlparse(text)
    if parsed.scheme.lower() not in URL_SCHEMES or not parsed.netloc:
        raise ValidationError(f"Поле «{field}» должно быть ссылкой http или https")
    return text


def require_track_id(value: object, field: str = "Идентификатор") -> str:

    text = require_text(value, field, max_length=128)
    if not TRACK_ID_RE.match(text):
        raise ValidationError(f"Поле «{field}» содержит недопустимые символы")
    return text


def validate_search(query: object, limit: object) -> tuple[str, int]:

    text = require_text(query, "Поисковый запрос", max_length=MAX_QUERY)
    count = require_int(limit, "Лимит", minimum=1, maximum=500)
    return text, count


def validate_link(url: object) -> str:

    return require_url(url, "Ссылка")


def validate_track(track: Track) -> None:

    require_text(track.provider, "Источник", max_length=40)
    require_track_id(track.provider_id, "Идентификатор трека")
    require_text(track.title, "Название трека", max_length=MAX_TITLE)
    if track.duration is not None:
        require_int(
            track.duration,
            "Длительность",
            minimum=0,
            maximum=MAX_DAILY_SECONDS,
        )
    if track.stream_url:
        require_url(track.stream_url, "Ссылка на поток")


def require_unique(items: list[object], field: str) -> None:

    seen: set[str] = set()
    for item in items:
        key = require_text(getattr(item, field, None), field, max_length=128)
        if key in seen:
            raise ValidationError(f"Повторяющееся значение «{field}»: {key}")
        seen.add(key)


def ensure_writable_dir(path: Path) -> Path:

    target = Path(path)
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StorageError(f"Не удалось создать папку «{target}»", detail=exc) from exc
    if not target.is_dir():
        raise StorageError(f"Путь «{target}» не является папкой")
    if not os.access(target, os.W_OK):
        raise AccessError(f"Нет прав на запись в папку «{target}»")
    return target


def validate_settings(settings: object) -> None:

    require_int(getattr(settings, "workers", None), "Число потоков", minimum=1, maximum=32)
    require_int(getattr(settings, "retries", None), "Повторы", minimum=1, maximum=10)
    require_int(getattr(settings, "timeout", None), "Таймаут", minimum=1, maximum=300)
    require_text(getattr(settings, "template", None), "Шаблон пути", max_length=200)

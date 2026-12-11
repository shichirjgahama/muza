from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from urllib.parse import parse_qs

from .errors import ValidationError

logger = logging.getLogger(__name__)

TOKEN_RE = re.compile(r"^(?:y0_[A-Za-z0-9._-]+|[A-Za-z0-9._-]{32,})$")

ENV_PREFIXES = ("YANDEX_TOKEN=", "YANDEX_MUSIC_TOKEN=")


class YandexTokenError(ValidationError):
    pass


def _validate(value: str) -> str:
    value = value.strip()
    if not value:
        return value
    if not TOKEN_RE.match(value):
        raise YandexTokenError(
            "токен Яндекс Музыки имеет неверный формат: ожидается строка вида y0_..."
        )
    return value


@dataclass(frozen=True)
class YandexToken:
    value: str
    expires_in: int | None = None

    @property
    def lifetime(self) -> str:
        if not self.value:
            return "нет токена"
        if self.expires_in is None:
            return "без срока"
        hours, remainder = divmod(self.expires_in, 3600)
        if hours >= 1:
            return f"{hours} ч"
        return f"{max(1, remainder // 60)} мин"


def _payload(text: str) -> str | None:
    if "#" in text:
        fragment = text.split("#", 1)[1]
        if "access_token=" in fragment:
            return fragment
    if "?" in text:
        query = text.split("?", 1)[1]
        if "access_token=" in query:
            return query
    if "access_token=" in text:
        return text
    return None


def parse(raw: str | None) -> YandexToken:
    text = (raw or "").strip().strip('"').strip("'").strip()
    if not text:
        return YandexToken("")

    upper = text.upper()
    for prefix in ENV_PREFIXES:
        if upper.startswith(prefix):
            text = text[len(prefix) :].strip()
            break

    payload = _payload(text)
    if payload is None:
        if "://" in text or text.startswith(("music.yandex.", "oauth.yandex.")):
            raise YandexTokenError(
                "в строке нет access_token, скопируйте адрес целиком "
                "после подтверждения доступа или сам токен"
            )
        return YandexToken(_validate(text))

    params = parse_qs(payload, keep_blank_values=True)
    value = (params.get("access_token") or [""])[0].strip()
    if not value:
        raise YandexTokenError("параметр access_token пустой")
    value = _validate(value)

    expires_raw = (params.get("expires_in") or [""])[0]
    try:
        expires_in = int(expires_raw) if expires_raw else None
    except ValueError:
        expires_in = None

    return YandexToken(value=value, expires_in=expires_in)


def parse_safe(raw: str | None) -> YandexToken:

    try:
        return parse(raw)
    except YandexTokenError as exc:
        logger.warning("токен Яндекс Музыки проигнорирован: %s", exc)
        return YandexToken("")

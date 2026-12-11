from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from urllib.parse import parse_qs

from .errors import ValidationError

logger = logging.getLogger(__name__)

TOKEN_RE = re.compile(
    r"^(?:vk1\.[A-Za-z0-9._-]+|[0-9a-fA-F]{64}|[A-Za-z0-9._-]{32,})$"
)


def _validate(value: str) -> str:
    value = value.strip()
    if not value:
        return value
    if not TOKEN_RE.match(value):
        raise VkTokenError(
            "токен VK имеет неверный формат: ожидается строка вида vk1.a..., "
            "64 шестнадцатеричных символа или длинный служебный токен"
        )
    return value

ENV_PREFIXES = ("VK_TOKEN=", "VK_ACCESS_TOKEN=")


class VkTokenError(ValidationError):
    pass


@dataclass(frozen=True)
class VkToken:
    value: str
    user_id: str | None = None
    expires_in: int | None = None
    scope: str | None = None

    @property
    def lifetime(self) -> str:

        if not self.value:
            return "нет токена"
        if self.expires_in is None:
            return "без срока (offline)"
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


def parse(raw: str | None) -> VkToken:

    text = (raw or "").strip().strip('"').strip("'").strip()
    if not text:
        return VkToken("")

    upper = text.upper()
    for prefix in ENV_PREFIXES:
        if upper.startswith(prefix):
            text = text[len(prefix) :].strip()
            break

    payload = _payload(text)
    if payload is None:
        if "://" in text or text.startswith(("vk.com", "oauth.vk.com")):
            raise VkTokenError(
                "в строке нет access_token, скопируйте адрес целиком "
                "после входа или сам токен"
            )
        return VkToken(_validate(text))

    params = parse_qs(payload, keep_blank_values=True)
    value = (params.get("access_token") or [""])[0].strip()
    if not value:
        raise VkTokenError("параметр access_token пустой")
    value = _validate(value)

    expires_raw = (params.get("expires_in") or [""])[0]
    try:
        expires_in = int(expires_raw) if expires_raw else None
    except ValueError:
        expires_in = None

    return VkToken(
        value=value,
        user_id=(params.get("user_id") or [None])[0],
        expires_in=expires_in,
        scope=(params.get("scope") or [None])[0],
    )


def parse_safe(raw: str | None) -> VkToken:

    try:
        return parse(raw)
    except VkTokenError as exc:
        logger.warning("токен VK проигнорирован: %s", exc)
        return VkToken("")

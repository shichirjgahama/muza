from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from urllib.parse import urljoin

import requests

from .config import APP_DIR
from .errors import ProviderError

logger = logging.getLogger(__name__)

API = "https://api-v2.soundcloud.com"
MOBILE = "https://m.soundcloud.com"
HOME = "https://soundcloud.com"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
CACHE_PATH = APP_DIR / "soundcloud_client_id.txt"

NEXT_DATA = re.compile(
    r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL | re.IGNORECASE
)
CLIENT_ID_JSON = re.compile(r'"clientId"\s*:\s*"([A-Za-z0-9]{16,})"')
CLIENT_ID_ASSET = re.compile(r'client_id\s*[:=]\s*["\']([A-Za-z0-9]{16,})["\']')
SCRIPT_SRC = re.compile(r'<script[^>]+src="([^"]+)"', re.IGNORECASE)

MAX_ASSETS = 6


class ClientIdError(ProviderError):
    pass


def _find_key(payload, key: str) -> str | None:

    if isinstance(payload, dict):
        for name, value in payload.items():
            if name == key and isinstance(value, str) and len(value) >= 16:
                return value
            found = _find_key(value, key)
            if found:
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = _find_key(item, key)
            if found:
                return found
    return None


def parse_next_data(html: str) -> str | None:

    match = NEXT_DATA.search(html or "")
    if not match:
        return None
    raw = match.group(1)
    try:
        found = _find_key(json.loads(raw), "clientId")
    except ValueError:
        found = None
    if found:
        return found

    fallback = CLIENT_ID_JSON.search(raw)
    return fallback.group(1) if fallback else None


def parse_asset(script: str) -> str | None:

    match = CLIENT_ID_ASSET.search(script or "")
    return match.group(1) if match else None


def validate(session: requests.Session, client_id: str, timeout: int = 30) -> bool:

    if not client_id:
        return False
    try:
        response = session.get(
            f"{API}/search/tracks",
            params={"q": "test", "client_id": client_id, "limit": 1},
            timeout=timeout,
        )
        if response.status_code != 200:
            return False
        payload = response.json()
    except (requests.RequestException, ValueError):
        return False
    return isinstance(payload.get("collection"), list)


def _read_cache(path: Path) -> str | None:
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return value or None


def _write_cache(path: Path, client_id: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(client_id, encoding="utf-8")
    except OSError:

        pass


def _from_mobile(session: requests.Session, timeout: int) -> str | None:
    try:
        response = session.get(MOBILE, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException:
        return None
    return parse_next_data(response.text)


def _from_assets(session: requests.Session, timeout: int) -> str | None:
    try:
        response = session.get(HOME, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException:
        return None

    scripts = [urljoin(HOME, src) for src in SCRIPT_SRC.findall(response.text)]
    for url in scripts[:MAX_ASSETS]:
        try:
            asset = session.get(url, timeout=timeout)
            asset.raise_for_status()
        except requests.RequestException:
            continue
        found = parse_asset(asset.text)
        if found:
            return found
    return None


def discover(
    session: requests.Session | None = None,
    timeout: int = 30,
    cache_path: Path | None = None,
    override: str | None = None,
) -> str:

    session = session or requests.Session()
    session.headers.setdefault("User-Agent", USER_AGENT)
    cache = Path(cache_path) if cache_path else CACHE_PATH

    if override:
        if validate(session, override, timeout):
            _write_cache(cache, override)
            logger.info("soundcloud client id accepted from environment")
            return override
        raise ClientIdError(
            "MUZA_SOUNDCLOUD_CLIENT_ID задан, но SoundCloud его не принимает"
        )

    cached = _read_cache(cache)
    if cached and validate(session, cached, timeout):
        logger.debug("soundcloud client id loaded from cache: path=%s", cache)
        return cached

    for source, finder in (("mobile", _from_mobile), ("assets", _from_assets)):
        candidate = finder(session, timeout)
        if candidate and validate(session, candidate, timeout):
            _write_cache(cache, candidate)
            logger.info(
                "soundcloud client id discovered: source=%s path=%s", source, cache
            )
            return candidate

    logger.error("soundcloud client id not found")
    raise ClientIdError(
        "не удалось получить client_id SoundCloud. "
        "Задайте MUZA_SOUNDCLOUD_CLIENT_ID вручную"
    )

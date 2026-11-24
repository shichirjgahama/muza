from __future__ import annotations

from dataclasses import dataclass

import requests

from .config import Settings

CHECKS: list[tuple[str, dict]] = [
    ("users.get", {}),
    ("account.getProfileInfo", {}),
    ("audio.getCount", {}),
    ("audio.get", {"count": 3}),
    ("audio.search", {"q": "radiohead", "count": 3}),
    ("audio.getPopular", {"count": 3}),
    ("audio.searchPlaylists", {"q": "jazz", "count": 3}),
    ("catalog.getAudio", {}),
]


@dataclass
class ProbeResult:
    method: str
    ok: bool
    detail: str


def _describe(response) -> str:
    if isinstance(response, list):
        return f"ответ-список, элементов: {len(response)}"
    if not isinstance(response, dict):
        return f"ответ типа {type(response).__name__}"

    if "items" in response:
        items = response["items"]
        detail = f"items: {len(items)}"
        if items and isinstance(items[0], dict):
            first = items[0]
            url = str(first.get("url") or "")
            kind = "m3u8" if ".m3u8" in url else ("прямая ссылка" if url else "без url")
            detail += f"; первый: {first.get('artist')} — {first.get('title')} [{kind}]"
        return detail

    keys = ", ".join(sorted(response)[:6]) or "пусто"
    return f"поля: {keys}"


def run_checks(settings: Settings) -> list[ProbeResult]:
    session = requests.Session()
    session.headers["User-Agent"] = settings.vk_user_agent
    results: list[ProbeResult] = []

    for method, params in CHECKS:
        payload = {
            "access_token": settings.vk_token,
            "v": settings.vk_api_version,
            **params,
        }
        try:
            response = session.get(
                f"https://api.vk.com/method/{method}",
                params=payload,
                timeout=settings.timeout,
            )
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            results.append(ProbeResult(method, False, f"нет связи: {exc}"))
            continue

        if isinstance(data, dict) and "error" in data:
            error = data["error"]
            results.append(
                ProbeResult(
                    method,
                    False,
                    f"код {error.get('error_code')}: {error.get('error_msg')}",
                )
            )
            continue

        results.append(ProbeResult(method, True, _describe(data.get("response"))))

    return results

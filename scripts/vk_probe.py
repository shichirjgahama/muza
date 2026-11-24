from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from muza.config import Settings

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


def call(session: requests.Session, method: str, params: dict, settings: Settings):
    payload = {
        "access_token": settings.vk_token,
        "v": settings.vk_api_version,
        **params,
    }
    response = session.get(
        f"https://api.vk.com/method/{method}",
        params=payload,
        timeout=settings.timeout,
    )
    return response.status_code, response.json()


def describe(response) -> str:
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
            detail += (
                f"; первый: {first.get('artist')} — {first.get('title')}"
                f" [{kind}]"
            )
        return detail

    keys = ", ".join(sorted(response)[:6]) or "пусто"
    return f"поля: {keys}"


def main() -> int:
    settings = Settings()
    if not settings.vk_token:
        print("VK_TOKEN не задан. Смотрите docs/vk-research.md, раздел «Токен».")
        return 2

    session = requests.Session()
    session.headers["User-Agent"] = settings.vk_user_agent

    working_audio: list[str] = []
    print(f"Версия API: {settings.vk_api_version}\n")

    for method, params in CHECKS:
        try:
            status, payload = call(session, method, params, settings)
        except (requests.RequestException, ValueError) as exc:
            print(f"{method:24} НЕТ СВЯЗИ  {exc}")
            continue

        if isinstance(payload, dict) and "error" in payload:
            error = payload["error"]
            print(
                f"{method:24} ОШИБКА    код {error.get('error_code')}: "
                f"{error.get('error_msg')}"
            )
            continue

        print(f"{method:24} OK        {describe(payload.get('response'))}")
        if method.startswith("audio.") or method.startswith("catalog."):
            working_audio.append(method)

    print()
    if working_audio:
        print("Работают: " + ", ".join(working_audio))
        print("Именно их и стоит использовать в провайдере muza/providers/vk.py.")
    else:
        print("Ни один аудиометод не ответил — токен без нужных прав или устарел.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from muza.config import Settings
from muza.probe import run_checks


def main() -> int:
    settings = Settings()
    if not settings.vk_token:
        print("VK_TOKEN не задан. Смотрите docs/vk-research.md, раздел «Токен».")
        return 2

    print(f"Версия API: {settings.vk_api_version}\n")
    working: list[str] = []

    for result in run_checks(settings):
        mark = "OK      " if result.ok else "ОШИБКА  "
        print(f"{result.method:24} {mark} {result.detail}")
        if result.ok and result.method.startswith(("audio.", "catalog.")):
            working.append(result.method)

    print()
    if working:
        print("Работают: " + ", ".join(working))
        print("Именно их и стоит использовать в muza/providers/vk.py.")
    else:
        print("Ни один аудиометод не ответил — токен без нужных прав или устарел.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

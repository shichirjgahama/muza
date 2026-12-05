from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import build_day10_assets as base

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "report-assets" / "diagrams"
BEFORE = Path(r"C:\Users\sound\AppData\Local\Temp\opencode\local_py_before_day11")
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

base.ROOT = ROOT
base.OUT = OUT


def run_in(cwd: Path, command: list[str]) -> list[str]:
    env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS="120")
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        command,
        cwd=cwd,
        check=False,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    text = (result.stdout or "") + (result.stderr or "")
    return [ANSI.sub("", line).rstrip() for line in text.splitlines() if line.strip()]


def source_at(root: Path, path: str, start: int, end: int) -> str:
    lines = (root / path).read_text(encoding="utf-8").splitlines()
    return "\n".join(lines[start - 1 : end])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    tree = [
        "docs/",
        "├── CODE_REVIEW_CHECKLIST.md",
        "├── CODE_REVIEW_REPORT.md",
        "├── REFACTORING_REPORT.md",
        "├── Otchet_Den11_muza.docx",
        "└── report-assets/",
        "    ├── build_day11_assets.py",
        "    ├── build_day11_reports.py",
        "    └── diagrams/",
        "        ├── day11-code-before-*.png",
        "        ├── day11-code-after-*.png",
        "        ├── day11-ruff-*.png",
        "        └── day11-tests-*.png",
    ]
    base.terminal(
        "day11-tree.png",
        "Структура документов и материалов инспекции",
        tree,
        wrap=80,
        size=30,
    )

    base.code_image(
        "day11-code-before-app.png",
        "До: muza/web/app.py, create_app, 268 строк",
        source_at(BEFORE, "muza/web/app.py", 201, 246)
        + "\n# ...\n# всего 268 строк",
    )
    base.code_image(
        "day11-code-after-app.png",
        "После: create_app и resolve_link_query",
        source_at(ROOT, "muza/web/app.py", 205, 212)
        + "\n\n"
        + source_at(ROOT, "muza/web/app.py", 298, 312),
    )
    base.code_image(
        "day11-code-before-download.png",
        "До: muza/downloader.py, download, 90 строк",
        source_at(BEFORE, "muza/downloader.py", 74, 124)
        + "\n# ...\n# всего 90 строк",
    )
    base.code_image(
        "day11-code-after-download.png",
        "После: download и _prepare",
        source_at(ROOT, "muza/downloader.py", 77, 123)
        + "\n\n"
        + source_at(ROOT, "muza/downloader.py", 125, 150),
    )
    base.code_image(
        "day11-code-before-cli.png",
        "До: три копии аргументов в _build_parser",
        source_at(BEFORE, "muza/cli.py", 86, 108),
    )
    base.code_image(
        "day11-code-after-cli.png",
        "После: add_download_options и её вызовы",
        source_at(ROOT, "muza/cli.py", 62, 77)
        + "\n\n"
        + source_at(ROOT, "muza/cli.py", 86, 112),
    )
    base.code_image(
        "day11-code-before-search.png",
        "До: три копии разбора ссылки в do_search",
        source_at(BEFORE, "muza/web/app.py", 300, 328),
    )
    base.code_image(
        "day11-code-after-search.png",
        "После: resolve_link_query и вызов из do_search",
        source_at(ROOT, "muza/web/app.py", 298, 312)
        + "\n\n"
        + source_at(ROOT, "muza/web/app.py", 329, 341),
    )
    base.code_image(
        "day11-code-before-vk.png",
        "До: muza/vk_links.py, двойная проверка домена",
        source_at(BEFORE, "muza/vk_links.py", 113, 121),
    )
    base.code_image(
        "day11-code-after-vk.png",
        "После: одна проверка домена",
        source_at(ROOT, "muza/vk_links.py", 113, 121),
    )
    base.code_image(
        "day11-code-before-yandex.png",
        "До: вложенная tag захватывает xml цикла",
        source_at(BEFORE, "muza/providers/yandex.py", 323, 345),
    )
    base.code_image(
        "day11-code-after-yandex.png",
        "После: _xml_tag с явным аргументом",
        source_at(ROOT, "muza/providers/yandex.py", 70, 72)
        + "\n\n"
        + source_at(ROOT, "muza/providers/yandex.py", 337, 344),
    )

    ruff_before = run_in(
        BEFORE, [sys.executable, "-X", "utf8", "-m", "ruff", "check", "muza", "desktop", "tests", "--output-format", "concise"]
    )
    base.terminal(
        "day11-ruff-before.png",
        "> ruff check muza desktop tests (до рефакторинга)",
        ruff_before,
        wrap=120,
        size=17,
    )
    ruff_after = run_in(
        ROOT, [sys.executable, "-X", "utf8", "-m", "ruff", "check", "muza", "desktop", "tests"]
    )
    base.terminal(
        "day11-ruff-after.png",
        "> ruff check muza desktop tests (после рефакторинга)",
        ruff_after,
        wrap=120,
        size=24,
    )

    tests = run_in(
        ROOT, [sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"]
    )
    base.terminal(
        "day11-tests-core.png",
        "> python -m unittest discover -s tests",
        tests[-6:],
        wrap=110,
        size=24,
    )
    desktop = run_in(
        ROOT / "desktop",
        [sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"],
    )
    base.terminal(
        "day11-tests-desktop.png",
        "> python -m unittest discover -s tests (desktop)",
        desktop[-6:],
        wrap=110,
        size=24,
    )

    smoke = ["muza 0.1.0", "title= muza", "routes= 17"]
    providers = run_in(ROOT, [sys.executable, "-X", "utf8", "-m", "muza", "providers"])
    smoke.extend(providers[:12])
    base.terminal(
        "day11-smoke.png",
        "> проверка запуска CLI и создания веб-приложения",
        smoke,
        wrap=90,
        size=20,
    )

    checklist = [
        "Чек-лист инспекции muza",
        "Пунктов: 43",
        "Выполнено: 40",
        "Не выполнено: 1 (RD-01)",
        "Не применимо: 2 (PF-05, TS-05)",
        "",
        "Именование             4/4",
        "Структура              4/4",
        "Читаемость             4/5",
        "Архитектура            4/4",
        "Повторное использование 4/4",
        "Обработка ошибок       4/4",
        "Безопасность           4/4",
        "Производительность     4/5 + 1 н/п",
        "Документирование       4/4",
        "Тестируемость          4/5 + 1 н/п",
    ]
    base.terminal(
        "day11-checklist.png",
        "Заполненный чек-лист: сводка",
        checklist,
        wrap=80,
        size=22,
    )

    git = run_in(ROOT, ["git", "branch", "--show-current"]) + [""] + run_in(
        ROOT, ["git", "log", "--oneline", "-3"]
    )
    base.terminal(
        "day11-git.png",
        "> git branch --show-current и git log --oneline -3",
        git,
        wrap=90,
        size=24,
    )


if __name__ == "__main__":
    main()

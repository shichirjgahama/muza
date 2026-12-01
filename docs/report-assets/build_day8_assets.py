from __future__ import annotations

import sys
from pathlib import Path

from build_day7_assets import run, terminal

ROOT = Path(__file__).resolve().parents[2]
TESTING = ROOT / "docs" / "testing"

TREE = [
    "muza/",
    "├── core/            models.py, provider.py",
    "├── providers/       archive, audius, deezer, jamendo, vk,",
    "│                    yandex, soundcloud",
    "├── audio/           hls.py, mp4.py, paths.py, tags.py",
    "├── storage/         db.py (SQLite, история)",
    "├── web/             app.py, static/",
    "├── desktop/         bridge.py",
    "├── cli.py           точка входа консоли",
    "├── config.py        Settings из .env и окружения",
    "├── downloader.py    очередь, повторы, HLS, теги",
    "├── logging_setup.py application.log и маскирование",
    "├── errors.py        иерархия собственных исключений",
    "├── validation.py    проверки входных данных",
    "├── soundcloud_client.py  поиск и кэш client_id",
    "desktop/",
    "├── main.py          точка входа PySide6",
    "├── ui/download_window.py  Поиск, Загрузки, Настройки",
    "└── tests/           тесты окна",
    "tests/               192 теста ядра, 13 тестов desktop",
    "docs/",
    "├── Otchet_Den1-8_muza.docx  отчёты по дням практики",
    "├── research         vk-research, yandex-research, soundcloud-research",
    "├── report-assets   генераторы отчётов и диаграмм",
    "└── testing/         TEST_STRATEGY, TEST_SCENARIOS, TEST_CASES,",
    "                     TRACEABILITY_MATRIX",
    "CODING_STANDARDS.md, README.md, CREDITS.md, pyproject.toml",
    ".env.example, .env, .gitignore, .gitattributes",
]


def head_lines(path: Path, count: int) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line for line in lines[:count] if line.strip()]


def main() -> None:
    terminal("project-tree-day8.png", "C:\\Users\\sound\\muza", TREE, wrap=140)
    terminal(
        "test-strategy-day8.png",
        "> docs/testing/TEST_STRATEGY.md",
        head_lines(TESTING / "TEST_STRATEGY.md", 26),
        wrap=132,
    )
    terminal(
        "test-cases-day8.png",
        "> docs/testing/TEST_CASES.md",
        head_lines(TESTING / "TEST_CASES.md", 24),
        wrap=132,
    )
    terminal(
        "cli-tests-day8.png",
        "> python -m unittest discover -s tests",
        run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"]),
    )
    terminal(
        "git-day8.png",
        "> git log --oneline -2",
        run(["git", "log", "--oneline", "-2"]) + ["", "(committed on 01.12.2026)"],
    )


if __name__ == "__main__":
    main()

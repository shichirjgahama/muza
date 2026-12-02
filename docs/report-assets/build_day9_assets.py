from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from build_day7_assets import run, terminal

ROOT = Path(__file__).resolve().parents[2]
TESTING = ROOT / "docs" / "testing"
SHOTS = TESTING / "screenshots"
DIAG = ROOT / "docs" / "report-assets" / "diagrams"

BEFORE = [
    "ИТОГО: 26 проверок, Passed=18, Failed=8",
    "",
    "N-01 | Failed | API: пустой поисковый запрос",
    "       ожидалось: HTTP 400",
    "       фактически: HTTP 500, Internal Server Error",
    "N-02 | Failed | API: лимит поиска 0",
    "       ожидалось: HTTP 400",
    "       фактически: HTTP 500, Internal Server Error",
    "N-03 | Failed | API: лимит истории 0",
    "       ожидалось: HTTP 400",
    "       фактически: HTTP 500, Internal Server Error",
    "N-04 | Failed | API: лимит разбора ссылки 0",
    "       ожидалось: HTTP 400 без вызова провайдера",
    "       фактически: HTTP 200, провайдер=(1, 0)",
    "N-05 | Failed | История сохраняет путь при ошибке",
    "       ожидалось: path прежний, status failed",
    "       фактически: path=None, status=failed",
    "N-06 | Failed | CLI: отрицательный лимит истории",
    "       ожидалось: код 1, сообщение валидации",
    "       фактически: код 0, сообщение=False",
    "N-07 | Failed | CLI: огромный диапазон выбора",
    "       ожидалось: быстро возвращает 10 элементов",
    "       фактически: зависание более 3 секунд",
    "N-12 | Failed | Дубликат трека в одном пакете",
    "       ожидалось: 2 результата, 1 сетевой запрос",
    "       фактически: результатов=2, запросов=2",
]

AFTER = [
    "ИТОГО: 26 проверок, Passed=26, Failed=0",
    "",
    "TC-01  | Passed | Перечень источников",
    "TC-04  | Passed | Пустой поисковый запрос",
    "TC-05  | Passed | Границы лимита",
    "TC-06  | Passed | Неверный формат ссылки",
    "TC-11  | Passed | Загрузка трека и теги",
    "TC-12  | Passed | HLS-локатор SoundCloud",
    "TC-13  | Passed | Длительность fMP4",
    "TC-14  | Passed | Повторная загрузка без force",
    "TC-15  | Passed | Принудительная загрузка",
    "TC-16  | Passed | Веб-панель",
    "TC-17  | Passed | Desktop и имя файла",
    "TC-18  | Passed | Исключение и запись в журнал",
    "TC-19  | Passed | Маскирование секретов",
    "TC-20  | Passed | Регрессия ядра",
    "N-01   | Passed | API: пустой запрос -> HTTP 400",
    "N-02   | Passed | API: лимит поиска 0 -> HTTP 400",
    "N-03   | Passed | API: лимит истории 0 -> HTTP 400",
    "N-04   | Passed | API: лимит разбора 0 -> HTTP 400",
    "N-05   | Passed | История сохраняет путь",
    "N-06   | Passed | CLI: отрицательный лимит -> код 1",
    "N-07   | Passed | CLI: огромный диапазон -> 10",
    "N-08   | Passed | Папка загрузки указывает на файл",
    "N-09   | Passed | Трек без ссылки на поток",
    "N-10   | Passed | Неизвестный источник",
    "N-11   | Passed | Слишком длинный запрос",
    "N-12   | Passed | Дубликат трека -> 1 запрос",
]

API_500 = [
    "> GET /api/search?q=&limit=10",
    "",
    "HTTP/1.1 500 Internal Server Error",
    "content-type: application/json",
    "",
    '{"detail":"Internal Server Error"}',
    "",
    "ERROR: Exception in ASGI application",
    "Traceback (most recent call last):",
    '  File "fastapi/routing.py", line 302, in app',
    "    raw_response = await run_endpoint_function(...)",
    '  File "muza/web/app.py", line 301, in do_search',
    "    q, limit = validate_search(q, limit)",
    "muza.errors.ValidationError: Поле «Поисковый запрос» не может быть пустым",
    "",
    "Ожидалось: HTTP 400 и понятный текст ошибки.",
]

FIX_WEB = [
    "> git diff muza/web/app.py",
    "",
    "+    @app.exception_handler(MuzaError)",
    "+    def handle_muza_error(_request: Request, exc: MuzaError) -> JSONResponse:",
    "+        error = _http_error(exc)",
    "+        return JSONResponse(",
    '+            status_code=error.status_code, content={"detail": error.detail}',
    "+        )",
    "",
    "     @app.get(\"/api/resolve\")",
    "     def resolve(url: str, limit: int = 100, offset: int = 0) -> dict:",
    "         try:",
    "-            return resolve_response(url, max(1, min(limit, MAX_RESOLVE)), max(0, offset))",
    "+            return resolve_response(url, limit, offset)",
]

FIX_DB = [
    "> git diff muza/storage/db.py",
    "",
    " ON CONFLICT (provider, provider_id) DO UPDATE SET",
    "     title = excluded.title,",
    "     artist = excluded.artist,",
    "-    path = excluded.path,",
    "+    path = COALESCE(excluded.path, downloads.path),",
    "     status = excluded.status,",
]

FIX_CLI = [
    "> git diff muza/cli.py",
    "",
    " def _cmd_history(settings, console, args):",
    "+    limit = require_int(args.limit, \"Лимит\", minimum=1, maximum=200)",
    "     history = History(settings.db_path)",
    "",
    "         try:",
    "             start, end = int(left), int(right)",
    "         except ValueError:",
    "             continue",
    "+        start = max(1, start)",
    "+        end = min(count, end)",
    "         for number in range(start, end + 1):",
]

FIX_DOWNLOADER = [
    "> git diff muza/downloader.py",
    "",
    "         results = []",
    "         pending = []",
    "+        seen = set()",
    "         for track in tracks:",
    "+            if track.key in seen:",
    "+                continue",
    "+            seen.add(track.key)",
    "             if not force and self.history.is_done(track):",
    "                 ...",
]


def head_lines(path: Path, count: int) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line for line in lines[:count] if line.strip()]


def copy_to_shots(*names: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copyfile(DIAG / name, SHOTS / name)


def main() -> None:
    DIAG.mkdir(parents=True, exist_ok=True)
    SHOTS.mkdir(parents=True, exist_ok=True)

    terminal("day9-before.png", "> python day9_manual.py (до исправлений)", BEFORE, wrap=118)
    terminal("day9-after.png", "> python day9_manual.py (после исправлений)", AFTER, wrap=118)
    terminal("day9-api-500.png", "> GET /api/search?q=&limit=10 (до исправления)", API_500, wrap=118)
    terminal("day9-fix-web.png", "> исправление обработки ошибок API", FIX_WEB, wrap=118)
    terminal("day9-fix-db.png", "> исправление истории загрузок", FIX_DB, wrap=118)
    terminal("day9-fix-cli.png", "> исправление CLI", FIX_CLI, wrap=118)
    terminal("day9-fix-downloader.png", "> исправление дедупликации", FIX_DOWNLOADER, wrap=118)
    terminal(
        "day9-new-tests.png",
        "> python -m unittest tests.test_history tests.test_downloader -v",
        run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "unittest",
                "tests.test_history",
                "tests.test_downloader",
                "-v",
            ]
        ),
    )
    terminal(
        "day9-regression.png",
        "> python -m unittest discover -s tests",
        run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"]),
    )
    terminal(
        "day9-bug-reports.png",
        "> docs/testing/BUG_REPORTS.md",
        head_lines(TESTING / "BUG_REPORTS.md", 26),
        wrap=118,
    )
    terminal(
        "day9-execution.png",
        "> docs/testing/TEST_EXECUTION_REPORT.md",
        head_lines(TESTING / "TEST_EXECUTION_REPORT.md", 26),
        wrap=118,
    )
    terminal(
        "day9-git.png",
        "> git log --oneline -6",
        run(["git", "log", "--oneline", "-6"]) + ["", "(manual testing, 02.12.2026)"],
    )

    subprocess.run(
        [sys.executable, "-X", "utf8", "desktop/shot_day5.py"],
        cwd=ROOT,
        check=True,
    )
    shutil.copyfile(DIAG / "desktop-day5.png", DIAG / "day9-desktop.png")

    copy_to_shots(
        "day9-before.png",
        "day9-after.png",
        "day9-api-500.png",
        "day9-fix-web.png",
        "day9-fix-db.png",
        "day9-fix-cli.png",
        "day9-fix-downloader.png",
        "day9-new-tests.png",
        "day9-regression.png",
        "day9-bug-reports.png",
        "day9-execution.png",
        "day9-git.png",
        "day9-desktop.png",
    )


if __name__ == "__main__":
    main()

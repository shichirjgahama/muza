from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import build_day10_assets as base

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "report-assets" / "diagrams"
TEMP = Path(r"C:\Users\sound\AppData\Local\Temp\opencode")
base.ROOT = ROOT
base.OUT = OUT
base.TEMP = TEMP


def run(command: list[str], cwd: Path | None = None) -> list[str]:
    env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS="120")
    env["PYTHONPATH"] = str(ROOT)
    result = subprocess.run(
        command,
        cwd=cwd or ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    text = (result.stdout or "") + (result.stderr or "")
    return [line.rstrip() for line in text.splitlines() if line.strip()]


def function_text(source: str, name: str) -> str:
    lines = source.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.startswith(f"def {name}("):
            start = index
            break
    if start is None:
        return f"def {name}: не найдено"
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("def ") or lines[index].startswith("class "):
            end = index
            break
    return "\n".join(lines[start:end]).rstrip()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    after = load(TEMP / "metrics_local_after.json")
    before = load(TEMP / "metrics_muza_before.json")
    perf = load(TEMP / "metrics_muza.json")["performance"]

    tree = [
        "docs/",
        "├── metrics/",
        "│   ├── METRICS_PLAN.md",
        "│   ├── CODE_METRICS.md",
        "│   ├── PERFORMANCE_REPORT.md",
        "│   ├── UX_REPORT.md",
        "│   └── QUALITY_ASSESSMENT.md",
        "├── Otchet_Den12_muza.docx",
        "└── report-assets/",
        "    ├── build_day12_assets.py",
        "    ├── build_day12_reports.py",
        "    └── diagrams/",
    ]
    base.terminal("day12-tree.png", "Структура документов дня 12", tree, wrap=80, size=28)

    ruff = run([sys.executable, "-X", "utf8", "-m", "ruff", "check", "muza", "desktop", "tests"])
    base.terminal("day12-ruff.png", "> ruff check muza desktop tests", ruff, wrap=110, size=26)

    core = run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"])
    base.terminal("day12-tests-core.png", "> python -m unittest discover -s tests", core[-6:], wrap=110, size=24)

    desktop = run(
        [sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"],
        cwd=ROOT / "desktop",
    )
    base.terminal(
        "day12-tests-desktop.png",
        "> python -m unittest discover -s tests (desktop)",
        desktop[-6:],
        wrap=110,
        size=24,
    )

    coverage = run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "coverage",
            "report",
            "--data-file=.coverage.day12",
        ]
    )
    selected = [
        line
        for line in coverage
        if line.startswith("TOTAL")
        or "audio\\tags.py" in line
        or "downloader.py" in line
        or "web\\app.py" in line
        or "validation.py" in line
        or "storage\\db.py" in line
        or "vk_links.py" in line
    ]
    base.terminal("day12-coverage.png", "> coverage report (весь пакет muza)", selected, wrap=120, size=19)

    product = after["product"]
    metrics = [
        "Метрика                     Значение",
        "Файлов продукта             39",
        f"LOC                         {product['physical']}",
        f"CLOC                        {product['comments']}",
        f"SLOC                        {product['sloc']}",
        f"Функций и методов           {product['functions']}",
        f"Средний размер функции      {product['avg_function']}",
        f"Функций длиннее 50 строк    {product['large_50']}",
        f"Функций длиннее 80 строк    {product['large_80']}",
        f"Максимальная длина          {product['max_function']}",
        f"Средняя сложность           {product['complexity_avg']}",
        f"Максимальная сложность      {product['complexity_max']}",
        f"Сложность больше 10         {product['complexity_gt10']}",
        f"Сложность больше 15         {product['complexity_gt15']}",
    ]
    base.terminal("day12-metrics.png", "Сводные метрики исходного кода", metrics, wrap=90, size=23)

    top_functions = ["Файл / функция / строк"]
    for file, name, size in product["top_functions"][:8]:
        top_functions.append(f"{file} / {name} / {size}")
    base.terminal("day12-top-functions.png", "Самые длинные функции", top_functions, wrap=105, size=21)

    top_complex = ["Файл / функция / V(G)"]
    for file, name, value, line in product["top_complex"][:10]:
        top_complex.append(f"{file} / {name} / {value}")
    base.terminal("day12-complexity.png", "radon cc: самая высокая сложность", top_complex, wrap=100, size=21)

    duplication = after["duplication"]
    dup = [
        f"Окно поиска: {duplication['window']} строк",
        f"Дублирующихся фрагментов: {duplication['groups']}",
        f"Дублирующихся строк: {duplication['duplicated_lines']}",
        f"Доля от SLOC: {duplication['duplicated_lines'] / product['sloc'] * 100:.1f}%",
        "",
        "Основные места:",
        "muza/audio/tags.py - очистка тегов",
        "muza/downloader.py - финализация файла",
        "providers/* - блоки dataclass",
    ]
    base.terminal("day12-duplication.png", "Дублирование кода", dup, wrap=90, size=22)

    def avg(values: list[float]) -> float:
        return sum(values) / len(values)

    performance = [
        "Операция                     Среднее   Мин      Макс",
        f"Запуск, мс                   {avg(perf['startup_ms']):.2f}     {min(perf['startup_ms']):.2f}    {max(perf['startup_ms']):.2f}",
        f"История 100, мс              {avg(perf['history_load_ms']):.2f}      {min(perf['history_load_ms']):.2f}     {max(perf['history_load_ms']):.2f}",
        f"Сохранение 100, мс           {avg(perf['history_save100_ms']):.2f}   {min(perf['history_save100_ms']):.2f}   {max(perf['history_save100_ms']):.2f}",
        f"Пути 1000, мс                {avg(perf['path_build1000_ms']):.2f}    {min(perf['path_build1000_ms']):.2f}    {max(perf['path_build1000_ms']):.2f}",
        "",
        "Замеров на операцию: 5",
        "Среда: Windows 11, Python 3.14",
    ]
    base.terminal("day12-performance.png", "Производительность: 5 замеров", performance, wrap=95, size=21)

    ux = [
        "Сценарий                  Действий   Время, мс",
        "Поиск трека               3          1347,2",
        "Скачивание выбранного     4          1355,4",
        "Настройка папки           5          149,0",
        "",
        "Среднее число действий: 4",
        "Сеть имитировалась задержкой 1,2 с",
    ]
    base.terminal("day12-ux.png", "UX: три пользовательских сценария", ux, wrap=90, size=22)

    before_metrics = before["product"]
    after_metrics = after["product"]
    compare = [
        "Показатель                     До       После",
        f"Длина _search                  91       44",
        f"Сложность _search              25       14",
        f"Максимальная сложность         {before_metrics['complexity_max']}       {after_metrics['complexity_max']}",
        f"Функций длиннее 80 строк       {before_metrics['large_80']}        {after_metrics['large_80']}",
        f"Дублирующихся фрагментов       {before['duplication']['groups']}       {after['duplication']['groups']}",
        f"Дублирующихся строк            {before['duplication']['duplicated_lines']}      {after['duplication']['duplicated_lines']}",
        f"Средний размер функции         {before_metrics['avg_function']}    {after_metrics['avg_function']}",
    ]
    base.terminal("day12-before-after.png", "Сравнение до и после рекомендации R-01", compare, wrap=90, size=21)

    before_source = subprocess.check_output(
        ["git", "show", "HEAD:muza/desktop/bridge.py"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
    )
    after_source = (ROOT / "muza/desktop/bridge.py").read_text(encoding="utf-8")
    before_code = function_text(before_source, "_search")
    after_code = (
        function_text(after_source, "_search_yandex")
        + "\n\n"
        + function_text(after_source, "_search_soundcloud")
        + "\n\n"
        + function_text(after_source, "_search_vk")
        + "\n\n"
        + function_text(after_source, "_search")
    )

    def split_code(text: str, parts: int) -> list[str]:
        lines = text.splitlines()
        size = max(1, len(lines) // parts + 1)
        return ["\n".join(lines[index : index + size]) for index in range(0, len(lines), size)]

    before_parts = split_code(before_code, 2)
    after_parts = split_code(after_code, 2)
    base.code_image(
        "day12-code-before-1.png",
        "До: muza/desktop/bridge.py, _search, часть 1 из 2",
        before_parts[0],
    )
    base.code_image(
        "day12-code-before-2.png",
        "До: muza/desktop/bridge.py, _search, часть 2 из 2",
        before_parts[1],
    )
    base.code_image(
        "day12-code-after-1.png",
        "После: helper-функции разбора ссылок",
        after_parts[0],
    )
    base.code_image(
        "day12-code-after-2.png",
        "После: короткая _search и разбор VK",
        after_parts[1],
    )
    print("day12 assets ready")


if __name__ == "__main__":
    main()

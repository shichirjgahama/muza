from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import matplotlib
from PIL import Image, ImageDraw, ImageFont
from pygments.lexers import MarkdownLexer

import build_day10_assets as base

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "report-assets" / "diagrams"
TEMP = Path(r"C:\Users\sound\AppData\Local\Temp\opencode")
CLEAN = TEMP / "muza-full"
base.ROOT = ROOT
base.OUT = OUT
base.TEMP = TEMP
base.FONT = (
    Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf" / "DejaVuSansMono.ttf"
)


def run(
    command: list[str],
    cwd: Path | None = None,
    extra_env: dict[str, str] | None = None,
) -> list[str]:
    env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS="200")
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if extra_env:
        env.update(extra_env)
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


def head(path: Path, count: int) -> str:
    return "\n".join(path.read_text(encoding="utf-8").splitlines()[:count])


def headings(path: Path) -> list[str]:
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            lines.append(line)
    return lines


def raw_terminal(name: str, title: str, lines: list[str], size: int = 14) -> None:
    font = ImageFont.truetype(str(base.FONT), size)
    line_h = int(size * 1.5)
    pad = int(size * 1.2)
    width = 1700
    height = pad * 2 + line_h * (len(lines) + 1)
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width - 1, height - 1), outline="#2E74B5", width=2)
    draw.text((pad, pad), title, font=font, fill="#2E74B5")
    for index, line in enumerate(lines, start=1):
        draw.text((pad, pad + line_h * index), line, font=font, fill="#111111")
    image.save(OUT / name)
    print(f"{name}: {image.size}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    docs = ROOT / "docs"
    files = [
        "USER_GUIDE.md",
        "INSTALLATION_GUIDE.md",
        "TROUBLESHOOTING.md",
        "GIT_WORKFLOW.md",
        "RELEASE_NOTES.md",
        "index.html",
    ]
    tree = ["docs/"]
    for name in files:
        path = docs / name
        size = path.stat().st_size if path.exists() else 0
        tree.append(f"├── {name} ({size} байт)")
    tree.append("├── metrics/ (5 файлов метрик)")
    tree.append("├── report-assets/ (сборка отчётов и диаграмм)")
    tree.append("└── Otchet_Den14_muza.docx")
    base.terminal("day14-docs-tree.png", "Структура папки docs", tree, wrap=95, size=20)

    base.code_image(
        "day14-readme.png",
        "README.md, начало файла",
        head(ROOT / "README.md", 58),
        MarkdownLexer(),
    )
    base.code_image(
        "day14-user-guide.png",
        "docs/USER_GUIDE.md, оглавление",
        "\n".join(headings(docs / "USER_GUIDE.md")),
        MarkdownLexer(),
    )
    base.code_image(
        "day14-install-guide.png",
        "docs/INSTALLATION_GUIDE.md, оглавление",
        "\n".join(headings(docs / "INSTALLATION_GUIDE.md")),
        MarkdownLexer(),
    )
    base.code_image(
        "day14-troubleshooting.png",
        "docs/TROUBLESHOOTING.md, список проблем",
        "\n".join(
            line
            for line in headings(docs / "TROUBLESHOOTING.md")
            if line.startswith("## ")
        ),
        MarkdownLexer(),
    )

    clean_python = CLEAN / ".venv" / "Scripts" / "python.exe"
    home = str(CLEAN / "home")
    env = {"MUZA_HOME": home}
    version = run([str(clean_python), "-m", "muza", "--version"], extra_env=env)
    help_lines = run([str(clean_python), "-m", "muza", "--help"], extra_env=env)
    show = run([str(clean_python), "-m", "pip", "show", "muza"], extra_env=env)
    check = run([str(clean_python), "-m", "pip", "check"], extra_env=env)
    providers = run([str(clean_python), "-m", "muza", "providers"], extra_env=env)
    history = run([str(clean_python), "-m", "muza", "history", "-n", "2"], extra_env=env)
    base.terminal(
        "day14-install-check.png",
        "Проверка установки в чистом окружении",
        [
            "> python -m pip show muza",
            *show[:6],
            "",
            "> python -m pip check",
            *check,
            "",
            "> python -m muza --version",
            *version,
            "",
            "> python -m muza --help",
            *help_lines[:8],
        ],
        wrap=105,
        size=18,
    )
    raw_terminal(
        "day14-launch.png",
        "Запуск CLI: источники и история",
        ["> python -m muza providers", *providers, "", "> python -m muza history -n 2", *history],
    )

    tests = run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"])
    base.terminal(
        "day14-tests.png",
        "> python -m unittest discover -s tests",
        tests[-5:],
        wrap=110,
        size=20,
    )
    ruff = run([sys.executable, "-X", "utf8", "-m", "ruff", "check", "muza", "desktop", "tests"])
    base.terminal(
        "day14-ruff.png",
        "> ruff check muza desktop tests",
        ruff,
        wrap=110,
        size=16,
    )
    print("day14 assets ready")


if __name__ == "__main__":
    main()

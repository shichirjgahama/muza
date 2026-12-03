from __future__ import annotations

import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pygments import lex
from pygments.lexers import PythonLexer, YamlLexer
from pygments.styles import get_style_by_name
from pygments.token import Token

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "report-assets" / "diagrams"
TEMP = Path(r"C:\Users\sound\AppData\Local\Temp\opencode")
FONT = Path(r"C:\Windows\Fonts\consola.ttf")
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
COVER = (
    "muza/validation.py,muza/audio/paths.py,muza/audio/mp4.py,"
    "muza/core/models.py,muza/storage/db.py,muza/vk_links.py"
)


def run(command: list[str]) -> list[str]:
    env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS="120")
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    text = (result.stdout or "") + (result.stderr or "")
    return [ANSI.sub("", line).rstrip() for line in text.splitlines() if line.strip()]


def wrap_lines(lines: list[str], width: int) -> list[str]:
    result: list[str] = []
    for line in lines:
        result.extend(
            textwrap.wrap(
                line,
                width=width,
                subsequent_indent="    ",
                break_long_words=True,
                break_on_hyphens=False,
            )
            or [""]
        )
    return result


def terminal(
    path: str,
    title: str,
    lines: list[str],
    width: int = 1500,
    wrap: int = 150,
    size: int = 15,
) -> None:
    font = ImageFont.truetype(str(FONT), size)
    line_h, pad = int(size * 1.55), int(size * 1.2)
    shown = wrap_lines(lines, wrap)
    height = pad * 2 + line_h * (len(shown) + 1)
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width - 1, height - 1), outline="#2E74B5", width=2)
    draw.text((pad, pad), title, font=font, fill="#2E74B5")
    for index, line in enumerate(shown, start=1):
        draw.text((pad, pad + line_h * index), line, font=font, fill="#111111")
    image.save(OUT / path)
    print(f"{path}: {image.size}")


STYLE = get_style_by_name("default")


def token_color(token) -> str:
    current = token
    while current is not None:
        value = STYLE.styles.get(current)
        if value:
            for part in value.split():
                if part.startswith("#"):
                    return part
            return "#111111"
        current = current.parent
    return "#111111"


def code_image(path: str, title: str, code: str, lexer=None) -> None:
    lexer = lexer or PythonLexer()
    font = ImageFont.truetype(str(FONT), 20)
    line_h, pad, title_h, width = 27, 22, 46, 1200
    max_x = width - pad
    visual: list[list[tuple[str, str]]] = [[]]
    x = 0
    for token, value in lex(code, lexer):
        color = token_color(token)
        for char in value.replace("\t", "    "):
            if char == "\n":
                visual.append([])
                x = 0
                continue
            char_w = font.getlength(char)
            if x + char_w > max_x and visual[-1]:
                visual.append([("    ", "#777777")])
                x = font.getlength("    ")
            visual[-1].append((char, color))
            x += char_w
    height = pad * 2 + title_h + line_h * len(visual)
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width - 1, height - 1), outline="#2E74B5", width=2)
    draw.text((pad, pad), title, font=font, fill="#2E74B5")
    y = pad + title_h
    for line in visual:
        draw_x = pad
        for text, color in line:
            draw.text((draw_x, y), text, font=font, fill=color)
            draw_x += font.getlength(text)
        y += line_h
    image.save(OUT / path)
    print(f"{path}: {image.size}")


def source(start: int, end: int, path: str) -> str:
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    return "\n".join(lines[start - 1 : end])


def crop(source: Path, target: str, height: int) -> None:
    image = Image.open(source).convert("RGB")
    image = image.crop((0, 0, image.width, min(height, image.height)))
    border = ImageDraw.Draw(image)
    border.rectangle((0, 0, image.width - 1, image.height - 1), outline="#2E74B5", width=2)
    image.save(OUT / target)
    print(f"{target}: {image.size}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    tree = [
        "muza/",
        "├── muza/",
        "│   ├── validation.py",
        "│   ├── audio/paths.py",
        "│   ├── audio/mp4.py",
        "│   ├── core/models.py",
        "│   ├── storage/db.py",
        "│   └── vk_links.py",
        "├── tests/",
        "│   └── test_day10_automated.py",
        "├── docs/testing/",
        "│   ├── UNIT_TEST_REPORT.md",
        "│   └── COVERAGE_REPORT.md",
        "└── .github/workflows/tests.yml",
    ]
    terminal(
        "test-structure-day10.png",
        "Структура тестов и документации",
        tree,
        wrap=80,
        size=32,
    )

    code_image(
        "code-functions-day10-1.png",
        "muza/validation.py: require_int и validate_search",
        source(39, 78, "muza/validation.py"),
    )
    code_image(
        "code-functions-day10-2.png",
        "muza/audio/paths.py: sanitize и build_path",
        source(20, 76, "muza/audio/paths.py"),
    )
    code_image(
        "code-functions-day10-3.png",
        "muza/audio/mp4.py: set_duration",
        source(57, 101, "muza/audio/mp4.py"),
    )
    code_image(
        "code-functions-day10-4.png",
        "muza/vk_links.py: проверка хоста и разбор ссылок",
        source(28, 31, "muza/vk_links.py")
        + "\n\n"
        + source(49, 56, "muza/vk_links.py")
        + "\n\n"
        + source(70, 102, "muza/vk_links.py"),
    )
    code_image(
        "code-functions-day10-5.png",
        "muza/storage/db.py: методы History.mark и History.recent",
        source(53, 106, "muza/storage/db.py"),
    )
    code_image(
        "code-functions-day10-6.png",
        "muza/core/models.py: свойства Track",
        source(25, 46, "muza/core/models.py"),
    )

    tests_text = (ROOT / "tests" / "test_day10_automated.py").read_text(encoding="utf-8")
    test_lines = tests_text.splitlines()
    code_image(
        "code-tests-day10-1.png",
        "tests/test_day10_automated.py: require_int",
        "\n".join(test_lines[16:54]),
    )
    code_image(
        "code-tests-day10-2.png",
        "tests/test_day10_automated.py: validate_search и sanitize",
        "\n".join(test_lines[54:89]),
    )
    code_image(
        "code-tests-day10-3.png",
        "tests/test_day10_automated.py: build_path и подготовка MP4",
        "\n".join(test_lines[89:143]),
    )
    code_image(
        "code-tests-day10-4.png",
        "tests/test_day10_automated.py: set_duration и ссылки VK",
        "\n".join(test_lines[143:203]),
    )
    code_image(
        "code-tests-day10-5.png",
        "tests/test_day10_automated.py: история и модель Track",
        "\n".join(test_lines[203:259]),
    )

    workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    code_image(
        "code-workflow-day10.png",
        ".github/workflows/tests.yml",
        workflow,
        YamlLexer(),
    )

    test_run = run(
        [sys.executable, "-X", "utf8", "-m", "unittest", "tests.test_day10_automated", "-v"]
    )
    terminal(
        "tests-run-day10.png",
        "> python -m unittest tests.test_day10_automated -v",
        test_run,
        wrap=110,
        size=24,
    )

    run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "coverage",
            "run",
            "--branch",
            f"--include={COVER}",
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests",
        ]
    )
    coverage = run([sys.executable, "-X", "utf8", "-m", "coverage", "report", "-m"])
    terminal(
        "coverage-day10.png",
        "> python -m coverage report -m",
        coverage,
        wrap=86,
        size=30,
    )

    crop(TEMP / "actions-success-test.png", "actions-success-day10.png", 620)
    crop(TEMP / "actions-fail-test.png", "actions-failure-day10.png", 940)
    crop(TEMP / "actions-list-test.png", "actions-list-day10.png", 700)

    commits = run(["git", "log", "--oneline", "-7"])
    terminal("git-day10.png", "> git log --oneline -7", commits, wrap=90, size=30)


if __name__ == "__main__":
    main()

from __future__ import annotations

import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "report-assets" / "diagrams"
FONT = Path(r"C:\Windows\Fonts\consola.ttf")
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def run(command: list[str]) -> list[str]:
    env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS="110")
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=240,
    )
    text = result.stdout or result.stderr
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


def terminal(path: str, title: str, lines: list[str], width: int = 1400, wrap: int = 130) -> None:
    font = ImageFont.truetype(str(FONT), 15)
    line_h, pad = 23, 18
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


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, "-X", "utf8", "docs/report-assets/d_day7.py"],
        cwd=ROOT,
        check=True,
    )

    terminal(
        "cli-empty-day7.png",
        '> python -m muza search ""',
        run([sys.executable, "-X", "utf8", "-m", "muza", "search", ""]),
    )
    terminal(
        "cli-range-day7.png",
        "> python -m muza search test -n 0",
        run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "muza",
                "search",
                "test",
                "-n",
                "0",
            ]
        ),
    )
    terminal(
        "cli-tests-day7.png",
        "> python -m unittest discover -s tests",
        run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"]),
    )

    run([sys.executable, "-X", "utf8", "docs/report-assets/error_demo.py"])
    log_file = ROOT / "docs" / "report-assets" / "logs-day7" / "application.log"
    lines = [
        line
        for line in log_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    terminal("error-log-day7.png", "> application.log", lines, wrap=138)

    commits = run(["git", "log", "--oneline", "-2"])
    terminal(
        "git-day7.png",
        "> git log --oneline -2",
        commits + ["", "(committed on 30.11.2026)"],
    )


if __name__ == "__main__":
    main()

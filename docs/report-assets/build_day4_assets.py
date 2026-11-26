from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "report-assets" / "diagrams"
FONT = Path(r"C:\Windows\Fonts\consola.ttf")

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def run(command: list[str]) -> list[str]:
    env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS="100")
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    text = result.stdout or result.stderr
    return [ANSI.sub("", line).rstrip() for line in text.splitlines() if line.strip()]


def terminal(path: str, title: str, lines: list[str], width: int = 1180) -> None:
    font = ImageFont.truetype(str(FONT), 17)
    line_h = 25
    pad = 22
    height = pad * 2 + line_h * (len(lines) + 1)
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width - 1, height - 1), outline="#2E74B5", width=2)
    draw.text((pad, pad), title, font=font, fill="#2E74B5")
    for index, line in enumerate(lines, start=1):
        draw.text((pad, pad + line_h * index), line[:110], font=font, fill="#111111")
    image.save(OUT / path)
    print(f"{path}: {image.size}")


TREE = [
    "muza/",
    "├── core/            models.py, provider.py",
    "├── providers/       archive, audius, deezer, jamendo, vk, yandex, youtube",
    "├── audio/           hls.py, paths.py, tags.py",
    "├── storage/         db.py",
    "├── web/             app.py, static/",
    "├── desktop/         bridge.py",
    "├── cli.py, config.py, downloader.py, probe.py",
    "├── vk_links.py, vk_token.py, yandex_token.py",
    "desktop/",
    "├── main.py",
    "├── ui/download_window.py",
    "└── tests/test_download_window.py",
    "tests/               test_yandex.py, test_bridge.py, test_web.py, ...",
    "docs/                Otchet_Den1-4_muza.docx, yandex-research.md,",
    "│                    report-assets/",
    "CODING_STANDARDS.md, README.md, CREDITS.md, pyproject.toml",
    ".env.example, .gitignore",
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    terminal("project-tree.png", "C:\\Users\\sound\\muza", TREE)
    terminal(
        "cli-providers.png",
        "> python -m muza providers",
        run([sys.executable, "-X", "utf8", "-m", "muza", "providers"]),
    )
    terminal(
        "cli-tests.png",
        "> python -m unittest discover -s tests",
        run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"]),
    )
    commits = run(["git", "log", "--oneline", "-4"])
    status = run(["git", "status", "--short"])
    terminal(
        "git-commits.png",
        "> git log --oneline -4",
        commits + ["", "> git status --short"] + (status or ["(чисто)"]),
    )


if __name__ == "__main__":
    main()

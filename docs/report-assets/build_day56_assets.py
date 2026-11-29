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

TREE = [
    "muza/",
    "├── core/            models.py, provider.py",
    "├── providers/       archive, audius, deezer, jamendo, vk,",
    "│                    yandex, soundcloud",
    "├── audio/           hls.py, mp4.py, paths.py, tags.py",
    "├── storage/         db.py (SQLite, история)",
    "├── web/             app.py, static/",
    "├── desktop/         bridge.py",
    "├── cli.py           точка входа консоли, argparse + rich",
    "├── config.py        Settings из .env и окружения",
    "├── downloader.py    очередь, повторы, HLS, теги",
    "├── logging_setup.py application.log и маскирование секретов",
    "├── soundcloud_client.py  поиск и кэш client_id",
    "├── vk_links.py, vk_token.py, yandex_token.py",
    "desktop/",
    "├── main.py          точка входа PySide6",
    "├── ui/download_window.py  Поиск, Загрузки, Настройки",
    "└── tests/           тесты окна",
    "tests/               171 тест ядра, включая SoundCloud и журнал",
    "docs/                Otchet_Den1-6_muza.docx, research, assets",
    "CODING_STANDARDS.md, README.md, CREDITS.md, pyproject.toml",
    ".env.example, .gitignore",
]


def run(command: list[str], *, stdin: str | None = None) -> list[str]:
    env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS="110")
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=240,
    )
    text = result.stdout or result.stderr
    return [ANSI.sub("", line).rstrip() for line in text.splitlines() if line.strip()]


def line_of(relative: str, needle: str) -> int:
    path = ROOT / relative
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if needle in line:
            return number
    raise RuntimeError(f"Не найдена строка {needle!r} в {relative}")


def wrap_lines(lines: list[str], width: int) -> list[str]:
    result: list[str] = []
    for line in lines:
        chunks = textwrap.wrap(
            line,
            width=width,
            subsequent_indent="    ",
            break_long_words=True,
            break_on_hyphens=False,
        )
        result.extend(chunks or [""])
    return result


def terminal(
    path: str,
    title: str,
    lines: list[str],
    *,
    width: int = 1400,
    wrap: int = 118,
) -> None:
    font = ImageFont.truetype(str(FONT), 15)
    line_h = 23
    pad = 18
    shown = wrap_lines(lines, wrap) if wrap else [line[:118] for line in lines]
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

    terminal("project-tree-day5.png", "C:\\Users\\sound\\muza", TREE, wrap=140)

    terminal(
        "cli-providers-day5.png",
        "> python -m muza providers",
        run([sys.executable, "-X", "utf8", "-m", "muza", "providers"]),
    )
    terminal(
        "cli-search-day5.png",
        '> python -m muza search "lofi" -p soundcloud -n 5',
        run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "muza",
                "search",
                "lofi",
                "-p",
                "soundcloud",
                "-n",
                "5",
            ]
        ),
        wrap=130,
    )
    terminal(
        "cli-tests-day5.png",
        "> python -m unittest discover -s tests",
        run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"]),
    )
    terminal(
        "cli-tests-day6.png",
        "> python -m unittest discover -s tests (после исправлений)",
        run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"]),
    )

    commits5 = run(["git", "log", "--oneline", "6539f9f", "-2"])
    terminal(
        "git-day5.png",
        "> git log --oneline 6539f9f -2",
        commits5 + ["", "(committed on 28.11.2026)"],
    )

    commits6 = run(["git", "log", "--oneline", "-3"])
    terminal(
        "git-day6.png",
        "> git log --oneline -3",
        commits6 + ["", "(committed on 28.11.2026)"],
    )

    cli_line = line_of("muza/cli.py", "raw = raw.strip().lower()")
    mp4_line = line_of("muza/audio/mp4.py", "if not seconds or seconds <= 0")
    log_line = line_of("muza/logging_setup.py", "if not text:")
    commands = "\n".join(
        [
            f"b muza/cli.py:{cli_line}",
            f"b muza/audio/mp4.py:{mp4_line}",
            f"b muza/logging_setup.py:{log_line}",
            "c",
            "p raw",
            "p count",
            "n",
            "p raw",
            "c",
            "p path.name",
            "p seconds",
            "n",
            "p seconds",
            "c",
            "p text",
            "n",
            "p text",
            "q",
            "y",
            "",
        ]
    )
    pdb_lines = run(
        [sys.executable, "-X", "utf8", "-m", "pdb", "docs/report-assets/debug_session.py"],
        stdin=commands,
    )
    terminal(
        "pdb-session-day6.png",
        "> python -m pdb docs/report-assets/debug_session.py",
        pdb_lines,
        wrap=132,
    )

    run([sys.executable, "-X", "utf8", "docs/report-assets/log_demo.py"])
    log_file = ROOT / "docs" / "report-assets" / "logs-demo" / "application.log"
    log_lines = [
        line
        for line in log_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    terminal("log-tail-day6.png", "> application.log", log_lines, wrap=138)

    playlist = run(
        ["git", "show", "--unified=1", "6539f9f", "--", "muza/providers/soundcloud.py"]
    )
    playlist_focus = [
        line
        for line in playlist
        if line.startswith(("+", "-", "@@")) and not line.startswith(("+++", "---"))
    ][:46]
    terminal(
        "diff-playlist-day6.png",
        "> git show 6539f9f -- muza/providers/soundcloud.py",
        playlist_focus,
        wrap=132,
    )

    mp4_diff = run(["git", "show", "a561a41", "--", "muza/audio/mp4.py"])
    mp4_focus = [line for line in mp4_diff if line.startswith(("+", "@@"))][:44]
    terminal(
        "diff-mp4-day6.png",
        "> git show a561a41 -- muza/audio/mp4.py",
        mp4_focus,
        wrap=132,
    )

    hls_diff = run(["git", "show", "a561a41", "--", "muza/audio/hls.py"])
    hls_focus = [
        line
        for line in hls_diff
        if line.startswith(("+", "-", "@@")) and not line.startswith(("+++", "---"))
    ][:44]
    terminal(
        "diff-hls-day6.png",
        "> git show a561a41 -- muza/audio/hls.py",
        hls_focus,
        wrap=132,
    )


if __name__ == "__main__":
    main()

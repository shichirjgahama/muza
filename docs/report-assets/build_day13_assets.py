from __future__ import annotations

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


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    status = run(["git", "status"])
    remote = run(["git", "remote", "-v"])
    base.terminal(
        "day13-status.png",
        "Состояние репозитория",
        status + [""] + remote,
        wrap=100,
        size=20,
    )

    branches = run(["git", "branch", "-a"])
    base.terminal(
        "day13-branches-local.png",
        "Список веток",
        branches,
        wrap=90,
        size=20,
    )

    graph = run(["git", "log", "--oneline", "--graph", "--all", "-32"])
    base.terminal(
        "day13-graph.png",
        "История коммитов и слияний",
        graph,
        wrap=100,
        size=26,
    )

    tags = run(["git", "tag", "-n"])
    show = run(["git", "show", "v1.0.0", "--stat", "--oneline"])
    base.terminal(
        "day13-tag.png",
        "Тег v1.0.0",
        tags + [""] + show[:14],
        wrap=100,
        size=24,
    )

    conflict_path = TEMP / "day13_conflict.txt"
    conflict = conflict_path.read_text(encoding="utf-8").splitlines()
    base.terminal(
        "day13-conflict.png",
        "Конфликт: маркеры в docs/CONFLICT_DEMO.md",
        conflict,
        wrap=90,
        size=18,
    )

    resolved = (ROOT / "docs" / "CONFLICT_DEMO.md").read_text(encoding="utf-8").splitlines()
    base.terminal(
        "day13-conflict-resolved.png",
        "После разрешения: маркеров нет",
        resolved,
        wrap=90,
        size=16,
    )

    versions = [
        "pyproject.toml",
        *[line for line in run(["findstr", "/n", "version", "pyproject.toml"])],
        "",
        "muza/__init__.py",
        *[line for line in run(["findstr", "/n", "version", "muza\\__init__.py"])],
    ]
    base.terminal(
        "day13-version.png",
        "Версия проекта перед релизом",
        versions,
        wrap=90,
        size=16,
    )

    tests = run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"])
    base.terminal(
        "day13-tests-core.png",
        "> python -m unittest discover -s tests",
        tests[-5:],
        wrap=110,
        size=20,
    )
    desktop = run(
        [sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"],
        cwd=ROOT / "desktop",
    )
    base.terminal(
        "day13-tests-desktop.png",
        "> python -m unittest discover -s tests (desktop)",
        desktop[-5:],
        wrap=110,
        size=20,
    )
    ruff = run([sys.executable, "-X", "utf8", "-m", "ruff", "check", "muza", "desktop", "tests"])
    base.terminal(
        "day13-ruff.png",
        "> ruff check muza desktop tests",
        ruff,
        wrap=110,
        size=16,
    )

    tree = [
        "docs/",
        "├── GIT_WORKFLOW.md",
        "├── CONFLICT_DEMO.md",
        "├── CONFLICT_RESOLUTION.md",
        "├── RELEASE_NOTES.md",
        "├── index.html",
        "├── .nojekyll",
        "└── Otchet_Den13_muza.docx",
        "CHANGELOG.md",
        "README.md",
        "pyproject.toml",
    ]
    base.terminal(
        "day13-tree.png",
        "Документы дня 13",
        tree,
        wrap=80,
        size=22,
    )
    print("day13 assets ready")


if __name__ == "__main__":
    main()

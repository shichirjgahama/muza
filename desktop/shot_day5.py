from __future__ import annotations

import os
import tempfile
from pathlib import Path

_home = tempfile.mkdtemp(prefix="muza-shot-")
os.environ["MUZA_HOME"] = _home
os.environ["MUZA_MUSIC_DIR"] = str(Path(_home) / "Music")

from PySide6.QtWidgets import QApplication

from ui.download_window import DownloadWindow

OUT = (
    Path(__file__).resolve().parents[1]
    / "docs"
    / "report-assets"
    / "diagrams"
    / "desktop-day5.png"
)


def main() -> None:
    app = QApplication([])
    window = DownloadWindow()
    window.resize(1400, 820)
    window.show()
    app.processEvents()
    window.grab().save(str(OUT))
    print(f"{OUT}: {window.size().width()}x{window.size().height()}")


if __name__ == "__main__":
    main()

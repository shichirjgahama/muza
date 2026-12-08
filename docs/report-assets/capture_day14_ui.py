from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "desktop"))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
home = tempfile.mkdtemp(prefix="muza-day14-")
os.environ["MUZA_HOME"] = home
os.environ["MUZA_MUSIC_DIR"] = str(Path(home) / "Music")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from ui.download_window import DownloadWindow

OUT = ROOT / "docs" / "report-assets" / "diagrams"

SOURCES = [
    {"name": "vk", "title": "VK Музыка", "available": True, "reason": ""},
    {"name": "yandex", "title": "Яндекс Музыка", "available": True, "reason": ""},
    {"name": "soundcloud", "title": "SoundCloud", "available": True, "reason": ""},
    {"name": "audius", "title": "Audius", "available": True, "reason": ""},
]

FOUND = [
    {"id": "a1", "title": "Midnight City", "artist": "[audius] M83", "duration": 243},
    {"id": "a2", "title": "Outro", "artist": "[audius] M83", "duration": 214},
    {"id": "a3", "title": "Wait", "artist": "[soundcloud] M83", "duration": 185},
    {"id": "a4", "title": "Solitude", "artist": "[audius] M83", "duration": 232},
    {"id": "a5", "title": "Steve McQueen", "artist": "[yandex] M83", "duration": 228},
]

COLLECTION = {
    "title": "Hurry Up, We're Dreaming",
    "kind": "album",
    "provider": "audius",
    "total": 22,
}


def capture(window: DownloadWindow, name: str) -> None:
    QApplication.processEvents()
    path = OUT / name
    window.grab().save(str(path))
    print(name, path.stat().st_size)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    with patch("muza.desktop.bridge.sources", return_value=SOURCES):
        window = DownloadWindow()
        window.resize(1180, 760)
        window.show()
        QApplication.processEvents()
        capture(window, "day14-ui-search-empty.png")

        reply = {
            "data": FOUND,
            "total": 22,
            "next_offset": 5,
            "collection": COLLECTION,
        }
        with patch("muza.desktop.bridge.api", return_value=reply):
            window.query.setText("m83")
            window.do_search()
        window.table.item(0, 0).setCheckState(Qt.Checked)
        window.table.item(1, 0).setCheckState(Qt.Checked)
        window.update_download_button()
        capture(window, "day14-ui-search-results.png")

        window.active_downloads = {
            "a1": {
                "id": "a1",
                "title": "Midnight City",
                "meta": "audius · M83",
                "status": "running",
                "done": 73400320,
                "total": 104857600,
                "percent": 70,
                "speed": 2400000,
                "eta": 13,
                "path": "",
                "error": "",
            },
            "a2": {
                "id": "a2",
                "title": "Outro",
                "meta": "audius · M83",
                "status": "done",
                "done": 89128960,
                "total": 89128960,
                "percent": 100,
                "speed": 0,
                "eta": 0,
                "path": r"C:\Users\sound\Music\muza\M83\Hurry Up, We're Dreaming\02 - Outro.m4a",
                "error": "",
            },
            "a3": {
                "id": "a3",
                "title": "Wait",
                "meta": "soundcloud · M83",
                "status": "failed",
                "done": 0,
                "total": 0,
                "percent": 0,
                "speed": 0,
                "eta": None,
                "path": "",
                "error": "Источник временно недоступен, повторите позже",
            },
        }
        window._render_downloads()
        window.switch_page(1, "Загрузки")
        capture(window, "day14-ui-downloads.png")

        window.switch_page(2, "Настройки")
        window.vk_field.setText("vk1.a.example-token")
        window.yandex_field.setText("y0_example-token")
        window.dir_field.setText(r"C:\Users\sound\Music\muza")
        capture(window, "day14-ui-settings.png")

        window.switch_page(0, "Поиск")
        window.download_filter = "all"
        window._show_collection(COLLECTION)
        window.query.setText("https://audius.co/m83/hurry-up-we-are-dreaming")
        capture(window, "day14-ui-collection.png")

    window.close()
    app.processEvents()


if __name__ == "__main__":
    main()

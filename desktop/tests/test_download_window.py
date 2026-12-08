from __future__ import annotations

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import (
        QApplication,
        QLabel,
        QMessageBox,
        QProgressBar,
        QPushButton,
    )
    from ui.download_window import DownloadWindow, _fmt_duration
except ImportError:
    QApplication = QPushButton = QDesktopServices = Qt = QProgressBar = None
    QLabel = QMessageBox = None
    DownloadWindow = _fmt_duration = None


SOURCES = [
    {"name": "vk", "title": "VK Музыка", "available": True, "reason": ""},
    {"name": "yandex", "title": "Яндекс Музыка", "available": True, "reason": ""},
]

FOUND = [
    {
        "id": "mz000001",
        "title": "Creep",
        "artist": "[vk] Radiohead",
        "cover": "",
        "duration": 239,
    },
    {
        "id": "mz000002",
        "title": "Karma Police",
        "artist": "Radiohead",
        "cover": "",
        "duration": 261,
    },
]


@unittest.skipIf(QApplication is None, "нет PySide6")
class DownloadWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        with patch("muza.desktop.bridge.sources", return_value=SOURCES):
            cls.window = DownloadWindow()

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.app.processEvents()

    def setUp(self):
        self.window.table.setRowCount(0)
        self.window.query.clear()
        self.window.search_status.clear()

    def test_three_tabs(self):
        self.assertEqual(self.window.stack.count(), 3)
        labels = [
            button.text().strip()
            for button in self.window.findChildren(QPushButton)
            if button.isCheckable()
        ]
        self.assertEqual(labels, ["Поиск", "Загрузки", "Настройки"])

    def test_no_player_left(self):
        self.assertFalse(hasattr(self.window, "player"))
        self.assertFalse(hasattr(self.window, "play"))

    def test_downloads_tab_has_folder_button(self):
        buttons = [
            button
            for button in self.window.stack.widget(1).findChildren(QPushButton)
            if button.text() == "Открыть папку"
        ]
        self.assertEqual(len(buttons), 1)
        with patch.object(QDesktopServices, "openUrl", return_value=True) as open_url:
            self.window.open_folder()
        self.assertTrue(open_url.called)

    def test_breadcrumb_shows_only_current_section(self):
        self.window.switch_page(1, "Загрузки")
        self.assertEqual(self.window.breadcrumb.text(), "Загрузки")
        self.window.switch_page(0, "Поиск")

    def test_collection_bar_shows_playlist_info(self):
        with patch(
            "muza.desktop.bridge.api",
            return_value={
                "data": FOUND,
                "total": 367,
                "collection": {
                    "title": "SUMMER VIBE",
                    "kind": "playlist",
                    "provider": "yandex",
                    "total": 367,
                },
            },
        ):
            self.window.query.setText("https://music.yandex.ru/playlists/x")
            self.window.do_search()

        self.assertFalse(self.window.collection_bar.isHidden())
        self.assertEqual(self.window.collection_title.text(), "SUMMER VIBE")
        self.assertEqual(
            self.window.collection_meta.text(),
            "Яндекс Музыка · Плейлист · 367 треков",
        )

    def test_search_hint_mentions_supported_sources(self):
        hint = self.window.findChild(QLabel, "searchHint")
        self.assertIsNotNone(hint)
        self.assertIn("SoundCloud", hint.text())
        self.assertIn("Яндекс Музыка", hint.text())

    def test_download_button_tracks_selection(self):
        with patch("muza.desktop.bridge.api", return_value={"data": FOUND}):
            self.window.query.setText("radiohead")
            self.window.do_search()
        self.assertFalse(self.window.download_button.isEnabled())
        self.assertEqual(self.window.download_button.text(), "Скачать выбранное")

        self.window.select_all()
        self.assertTrue(self.window.download_button.isEnabled())
        self.assertEqual(self.window.download_button.text(), "Скачать выбранное (2)")

    def test_duration_is_formatted(self):
        self.assertEqual(_fmt_duration(239), "3:59")
        self.assertEqual(_fmt_duration(3661), "1:01:01")
        self.assertEqual(_fmt_duration(None), "0:00")

    def test_progress_updates_download_card(self):
        self.window.active_downloads["mz-progress"] = {
            "id": "mz-progress",
            "title": "Creep",
            "meta": "yandex · Radiohead",
            "status": "queued",
            "done": 0,
            "total": 100,
            "percent": 0,
            "speed": 0,
            "eta": None,
            "path": "",
            "error": "",
        }
        self.window.on_progress_bytes("mz-progress", 68, 100)

        bars = list(self.window.stack.widget(1).findChildren(QProgressBar))
        self.assertTrue(bars)
        self.assertEqual(bars[0].value(), 68)

    def test_sources_become_checkboxes(self):
        checks = self.window.source_checks
        self.assertEqual(list(checks), ["vk", "yandex"])
        self.assertTrue(all(box.isChecked() for box in checks.values()))

    def test_search_fills_table_and_marks_provider(self):
        self.window.query.setText("radiohead")
        with patch(
            "muza.desktop.bridge.api",
            return_value={"data": FOUND, "total": len(FOUND)},
        ) as api:
            self.window.do_search()

        api.assert_called_once()
        self.assertEqual(self.window.table.rowCount(), 2)
        self.assertEqual(self.window.table.item(0, 1).text(), "vk")
        self.assertEqual(self.window.table.item(0, 2).text(), "Radiohead")
        self.assertEqual(self.window.table.item(0, 4).text(), "3:59")
        self.assertEqual(self.window.table.item(1, 1).text(), "")
        self.assertIn("2", self.window.search_status.text())

    def test_select_all_checks_every_row(self):
        with patch("muza.desktop.bridge.api", return_value={"data": FOUND}):
            self.window.query.setText("radiohead")
            self.window.do_search()
        self.window.select_all()
        for row in range(self.window.table.rowCount()):
            self.assertEqual(
                self.window.table.item(row, 0).checkState(),
                Qt.Checked,
            )

    def test_load_more_appends_tracks(self):
        page1 = {
            "data": [FOUND[0]],
            "total": 4,
            "next_offset": 1,
        }
        page2 = {
            "data": [FOUND[1], FOUND[0]],
            "total": 4,
            "next_offset": 4,
        }
        with patch("muza.desktop.bridge.api", side_effect=[page1, page2]) as api:
            self.window.query.setText("radiohead")
            self.window.do_search()
            self.assertTrue(self.window.more_button.isEnabled())
            self.window.load_more()

        self.assertEqual(api.call_count, 2)
        self.assertEqual(api.call_args.kwargs["offset"], 1)
        self.assertEqual(self.window.table.rowCount(), 2)
        self.assertFalse(self.window.more_button.isEnabled())

    def test_save_settings_writes_file(self):
        self.window.vk_field.setText("vk-token")
        self.window.dir_field.setText("C:/Music")
        with (
            patch("ui.download_window.save_desktop_settings") as save,
            patch.object(QMessageBox, "information", return_value=None),
        ):
            self.window.save_settings()
        save.assert_called_once()
        values = save.call_args.kwargs
        self.assertEqual(values["vk_token"], "vk-token")
        self.assertEqual(values["music_dir"], "C:/Music")

    def test_search_without_selection_downloads_nothing(self):
        with patch("muza.desktop.bridge.api", return_value={"data": FOUND}):
            self.window.query.setText("radiohead")
            self.window.do_search()
        with patch("ui.download_window.DownloadWorker") as worker:
            self.window.start_download()
        worker.assert_not_called()


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication, QPushButton
except ImportError:
    QApplication = QPushButton = None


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
            from ui.download_window import DownloadWindow

            cls.window = DownloadWindow()

    @classmethod
    def tearDownClass(cls):
        cls.window.player.stop()
        cls.window.close()
        cls.app.processEvents()

    def setUp(self):
        self.window.table.setRowCount(0)
        self.window.query.clear()
        self.window.search_status.clear()

    def test_four_tabs(self):
        self.assertEqual(self.window.stack.count(), 4)
        labels = [
            button.text().strip()
            for button in self.window.findChildren(QPushButton)
            if button.isCheckable()
        ]
        self.assertEqual(labels, ["Поиск", "Загрузки", "История", "Настройки"])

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
        self.assertEqual(self.window.table.item(1, 1).text(), "")
        self.assertIn("2", self.window.search_status.text())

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

    def test_search_without_selection_downloads_nothing(self):
        with patch("muza.desktop.bridge.api", return_value={"data": FOUND}):
            self.window.query.setText("radiohead")
            self.window.do_search()
        with patch("ui.download_window.DownloadWorker") as worker:
            self.window.start_download()
        worker.assert_not_called()


if __name__ == "__main__":
    unittest.main()

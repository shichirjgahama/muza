from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import patch

try:
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import QApplication, QPushButton
except ImportError:
    QApplication = QPushButton = QDesktopServices = None


@unittest.skipIf(QApplication is None, "нет PySide6")
class FadeRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.home = tempfile.mkdtemp(prefix="pmw-test-")
        os.environ["USERPROFILE"] = cls.home
        cls.app = QApplication.instance() or QApplication([])
        from ui.window import Main

        cls.window = Main()

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.app.quit()

    def test_switch_keeps_fade_callable(self):
        self.window.switch(1)
        self.assertTrue(callable(self.window._fade))

    def test_fade_can_still_be_called(self):
        self.window.switch(1)
        self.window._fade(0.0, 0.5, 1)
        self.assertIsNotNone(self.window._fa)

    def test_downloads_tab_has_folder_button(self):
        self.window.nav(6)
        buttons = [
            button
            for button in self.window.dlpage.findChildren(QPushButton)
            if button.text() == "Открыть папку"
        ]
        self.assertEqual(len(buttons), 1)

        with patch.object(QDesktopServices, "openUrl", return_value=True) as open_url:
            self.window.open_downloads_folder()
        self.assertTrue(open_url.called)
        self.assertTrue(open_url.call_args.args[0].toLocalFile().endswith("downloads"))


if __name__ == "__main__":
    unittest.main()

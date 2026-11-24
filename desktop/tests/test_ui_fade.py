from __future__ import annotations

import os
import tempfile
import unittest

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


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


if __name__ == "__main__":
    unittest.main()

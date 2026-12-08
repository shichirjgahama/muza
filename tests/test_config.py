from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from muza import config


class DesktopSettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.path = root / "desktop.json"
        for name, value in (
            ("DESKTOP_SETTINGS", self.path),
            ("APP_DIR", root),
        ):
            patcher = patch.object(config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self.folder.cleanup)

    def test_save_writes_values(self) -> None:
        config.save_desktop_settings(
            vk_token="vk-token",
            yandex_token="yandex-token",
            music_dir="C:/Music",
        )
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["vk_token"], "vk-token")
        self.assertEqual(data["yandex_token"], "yandex-token")
        self.assertEqual(data["music_dir"], "C:/Music")

    def test_save_keeps_previous_values(self) -> None:
        config.save_desktop_settings(vk_token="first")
        config.save_desktop_settings(music_dir="D:/Audio")
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["vk_token"], "first")
        self.assertEqual(data["music_dir"], "D:/Audio")

    def test_load_returns_empty_for_broken_file(self) -> None:
        self.path.write_text("{broken", encoding="utf-8")
        self.assertEqual(config.load_desktop_settings(), {})

    def test_load_returns_empty_for_list(self) -> None:
        self.path.write_text("[]", encoding="utf-8")
        self.assertEqual(config.load_desktop_settings(), {})

    def test_apply_sets_missing_environment(self) -> None:
        self.path.write_text(json.dumps({"vk_token": "saved"}), encoding="utf-8")
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("VK_TOKEN", None)
            config.apply_desktop_settings()
            self.assertEqual(os.environ["VK_TOKEN"], "saved")

    def test_apply_keeps_existing_environment(self) -> None:
        self.path.write_text(json.dumps({"vk_token": "saved"}), encoding="utf-8")
        with patch.dict(os.environ, {"VK_TOKEN": "current"}, clear=False):
            config.apply_desktop_settings()
            self.assertEqual(os.environ["VK_TOKEN"], "current")


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import logging
import tempfile
import unittest
from pathlib import Path

from muza.config import Settings
from muza.logging_setup import (
    log_path,
    redact,
    setup_logging,
    shutdown_logging,
)


class RedactTests(unittest.TestCase):
    def test_masks_token_parameter(self):
        text = "GET /api?token=abc123&limit=5"
        self.assertEqual(redact(text), "GET /api?token=***&limit=5")

    def test_masks_environment_names(self):
        text = "YANDEX_TOKEN=secret-value VK_TOKEN=other"
        self.assertNotIn("secret-value", redact(text))
        self.assertNotIn("other", redact(text))

    def test_masks_bearer_header(self):
        text = "Authorization: Bearer abc.def.ghi"
        cleaned = redact(text)
        self.assertNotIn("abc.def.ghi", cleaned)
        self.assertIn("***", cleaned)

    def test_masks_json_fields(self):
        text = '{"client_id": "abc123", "password": "qwerty"}'
        cleaned = redact(text)
        self.assertNotIn("abc123", cleaned)
        self.assertNotIn("qwerty", cleaned)

    def test_keeps_plain_text(self):
        text = "track saved: provider=soundcloud id=42"
        self.assertEqual(redact(text), text)


class SetupTests(unittest.TestCase):
    def setUp(self):
        shutdown_logging()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(shutdown_logging)

    def test_writes_timestamp_level_and_module(self):
        folder = Path(self.temp.name)
        setup_logging(log_dir=folder, level="INFO")
        logging.getLogger("muza.downloader").info("track saved: id=%s", 42)
        shutdown_logging()

        text = log_path(folder).read_text(encoding="utf-8")
        self.assertIn("INFO muza.downloader track saved: id=42", text)
        self.assertRegex(text, r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")

    def test_redacts_before_writing(self):
        folder = Path(self.temp.name)
        setup_logging(log_dir=folder, level="DEBUG")
        logging.getLogger("muza.test").warning("token=%s", "super-secret")
        shutdown_logging()

        text = log_path(folder).read_text(encoding="utf-8")
        self.assertNotIn("super-secret", text)
        self.assertIn("token=***", text)

    def test_repeated_setup_does_not_duplicate_handlers(self):
        folder = Path(self.temp.name)
        first = setup_logging(log_dir=folder)
        second = setup_logging(log_dir=folder)
        self.assertIs(first, second)
        self.assertEqual(len(first.handlers), 1)

    def test_settings_log_dir_is_used(self):
        folder = Path(self.temp.name) / "custom"
        settings = Settings(log_dir=folder)
        setup_logging(settings, component="test")
        logging.getLogger("muza.test").info("written to settings folder")
        shutdown_logging()

        self.assertTrue((folder / "application.log").exists())

    def test_level_filters_debug(self):
        folder = Path(self.temp.name)
        setup_logging(log_dir=folder, level="INFO")
        logging.getLogger("muza.test").debug("hidden detail")
        shutdown_logging()

        text = log_path(folder).read_text(encoding="utf-8")
        self.assertNotIn("hidden detail", text)


if __name__ == "__main__":
    unittest.main()

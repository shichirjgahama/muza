from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from muza.core.models import Track
from muza.errors import (
    AccessError,
    MuzaError,
    NotFoundError,
    StorageError,
    ValidationError,
)
from muza.validation import (
    ensure_writable_dir,
    require_int,
    require_text,
    require_track_id,
    require_unique,
    require_url,
    validate_search,
    validate_settings,
    validate_track,
)


class ValidationTests(unittest.TestCase):
    def test_required_field(self):
        with self.assertRaises(ValidationError):
            require_text("", "Имя")

    def test_string_length(self):
        with self.assertRaises(ValidationError):
            require_text("x" * 201, "Имя", max_length=200)

    def test_integer_type_and_range(self):
        with self.assertRaises(ValidationError):
            require_int("10", "Лимит")
        with self.assertRaises(ValidationError):
            require_int(0, "Лимит", minimum=1)

    def test_url_format(self):
        with self.assertRaises(ValidationError):
            require_url("просто текст")
        self.assertEqual(require_url("https://example.com/a"), "https://example.com/a")

    def test_track_id_format(self):
        with self.assertRaises(ValidationError):
            require_track_id("bad id/with;chars")

    def test_unique_business_rule(self):
        tracks = [
            Track(provider="demo", provider_id="1", title="A"),
            Track(provider="demo", provider_id="1", title="B"),
        ]
        with self.assertRaises(ValidationError):
            require_unique(tracks, "provider_id")

    def test_validate_track(self):
        good = Track(
            provider="demo",
            provider_id="1",
            title="Track",
            stream_url="https://example.com/a.mp3",
        )
        validate_track(good)
        bad = Track(provider="demo", provider_id="", title="Track")
        with self.assertRaises(ValidationError):
            validate_track(bad)

    def test_validate_settings(self):
        class Settings:
            workers = 4
            retries = 3
            timeout = 30
            template = "{artist}/{title}"

        validate_settings(Settings())
        Settings.workers = 0
        with self.assertRaises(ValidationError):
            validate_settings(Settings())


class ExceptionScenarioTests(unittest.TestCase):

    def test_01_empty_data(self):
        with self.assertRaises(ValidationError) as context:
            validate_search("", 10)
        self.assertIn("не может быть пустым", context.exception.user_text())

    def test_02_wrong_type(self):
        with self.assertRaises(ValidationError) as context:
            require_int("five", "Лимит")
        self.assertIn("целым числом", context.exception.user_text())

    def test_03_out_of_range(self):
        with self.assertRaises(ValidationError) as context:
            require_int(600, "Лимит", minimum=1, maximum=500)
        self.assertIn("не больше 500", context.exception.user_text())

    def test_04_wrong_format(self):
        with self.assertRaises(ValidationError) as context:
            require_url("ftp://example.com")
        self.assertIn("ссылкой http или https", context.exception.user_text())

    def test_05_missing_object(self):
        exc = NotFoundError("Трек не найден")
        self.assertIsInstance(exc, MuzaError)
        self.assertEqual(exc.user_text(), "Трек не найден")

    def test_06_insufficient_rights(self):
        exc = AccessError()
        self.assertIsInstance(exc, MuzaError)
        self.assertIn("прав", exc.user_text().lower())

    def test_07_external_component_error(self):
        with tempfile.TemporaryDirectory() as folder:
            file_path = Path(folder) / "not-a-folder.txt"
            file_path.write_text("data", encoding="utf-8")
            with self.assertRaises(StorageError) as context:
                ensure_writable_dir(file_path)
        self.assertIn("Не удалось создать папку", context.exception.user_text())

    def test_08_artificial_exception(self):
        try:
            raise ValidationError("искусственно вызванное исключение")
        except MuzaError as exc:
            self.assertEqual(exc.user_text(), "искусственно вызванное исключение")
        else:
            self.fail("исключение не было перехвачено")


if __name__ == "__main__":
    unittest.main()

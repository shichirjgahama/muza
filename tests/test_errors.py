from __future__ import annotations

import unittest

from muza.errors import (
    AccessError,
    MuzaError,
    NotFoundError,
    ProviderError,
    StorageError,
    ValidationError,
)


class HierarchyTests(unittest.TestCase):
    def test_all_exceptions_share_base(self):
        for cls in (ValidationError, NotFoundError, AccessError, StorageError, ProviderError):
            self.assertTrue(issubclass(cls, MuzaError))

    def test_informative_default_messages(self):
        for cls in (ValidationError, NotFoundError, AccessError, StorageError, ProviderError):
            self.assertTrue(cls().user_text())

    def test_custom_message_is_kept(self):
        exc = ValidationError("Поле «Имя» обязательно")
        self.assertEqual(str(exc), "Поле «Имя» обязательно")
        self.assertEqual(exc.user_text(), "Поле «Имя» обязательно")

    def test_detail_is_not_shown_to_user(self):
        exc = StorageError("Не удалось открыть историю", detail="sqlite3: disk full")
        self.assertNotIn("sqlite3", exc.user_text())
        self.assertEqual(exc.detail, "sqlite3: disk full")

    def test_provider_error_inherits_app_error(self):
        self.assertTrue(issubclass(ProviderError, Exception))
        self.assertTrue(issubclass(ProviderError, MuzaError))


if __name__ == "__main__":
    unittest.main()

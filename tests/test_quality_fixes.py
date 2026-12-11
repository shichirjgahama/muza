from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from muza.cli import _search_tracks
from muza.config import Settings, _int
from muza.core.provider import search_many
from muza.errors import MuzaError, ValidationError
from muza.providers.archive import ArchiveProvider
from muza.validation import validate_track
from muza.vk_token import VkTokenError, parse
from muza.yandex_token import YandexTokenError
from muza.yandex_token import parse as parse_yandex

try:
    from muza.web.app import _resolve_out_dir
except ImportError:
    _resolve_out_dir = None


class IntegerEnvTests(unittest.TestCase):
    def test_valid_value(self):
        with patch.dict(os.environ, {"MUZA_TEST_INT": "7"}):
            self.assertEqual(_int("MUZA_TEST_INT", 4), 7)

    def test_missing_value_uses_default(self):
        with patch.dict(os.environ, {"MUZA_TEST_INT": ""}):
            self.assertEqual(_int("MUZA_TEST_INT", 4), 4)

    def test_invalid_value_is_reported(self):
        with (
            patch.dict(os.environ, {"MUZA_TEST_INT": "abc"}),
            self.assertRaises(ValidationError) as ctx,
        ):
            _int("MUZA_TEST_INT", 4)
        self.assertIn("MUZA_TEST_INT", str(ctx.exception))


class VkTokenFormatTests(unittest.TestCase):
    def test_oauth_token_is_accepted(self):
        self.assertEqual(parse("vk1.a.ABC-123_xyz").value, "vk1.a.ABC-123_xyz")

    def test_hex_token_is_accepted(self):
        value = "a" * 64
        self.assertEqual(parse(value).value, value)

    def test_garbage_is_rejected(self):
        with self.assertRaises(VkTokenError):
            parse("garbage")

    def test_page_url_without_token_is_rejected(self):
        with self.assertRaises(VkTokenError):
            parse("https://vk.com/audio")

    def test_empty_token_is_allowed(self):
        self.assertEqual(parse("").value, "")


class YandexTokenFormatTests(unittest.TestCase):
    def test_oauth_token_is_accepted(self):
        self.assertEqual(parse_yandex("y0_ABC-123_xyz").value, "y0_ABC-123_xyz")

    def test_long_token_is_accepted(self):
        value = "a" * 40
        self.assertEqual(parse_yandex(value).value, value)

    def test_garbage_is_rejected(self):
        with self.assertRaises(YandexTokenError):
            parse_yandex("garbage")


class SearchErrorTests(unittest.TestCase):
    def test_unknown_provider_is_an_error(self):
        tracks, errors = search_many(Settings(), ["nosuch"], "test", 1)
        self.assertEqual(tracks, [])
        self.assertTrue(errors)
        self.assertIn("Неизвестный провайдер", errors[0])

    def test_search_raises_when_every_source_failed(self):
        with self.assertRaises(MuzaError):
            _search_tracks(
                console=SilentConsole(),
                settings=Settings(),
                query="test",
                provider_names=["nosuch"],
                limit=1,
            )


class ArchiveTrackTests(unittest.TestCase):
    def test_provider_id_is_safe_and_passes_validation(self):
        class Response:
            def raise_for_status(self) -> None:
                pass

            def json(self) -> dict:
                return {
                    "files": [
                        {
                            "name": "01 - track with spaces.mp3",
                            "format": "VBR MP3",
                            "length": "125.5",
                        }
                    ]
                }

        class Session:
            def get(self, *_args, **_kwargs) -> Response:
                return Response()

        provider = ArchiveProvider(Settings())
        provider._session = Session()
        track = provider._resolve_item(
            {"identifier": "item/with/slash", "title": "Track"}
        )

        self.assertIsNotNone(track)
        validate_track(track)
        self.assertEqual(len(track.provider_id), 40)


class SilentConsole:
    def print(self, *_args, **_kwargs) -> None:
        pass


@unittest.skipIf(_resolve_out_dir is None, "не установлен fastapi")
class OutDirTests(unittest.TestCase):
    def test_none_keeps_default_directory(self):
        self.assertIsNone(_resolve_out_dir(None, Path(tempfile.gettempdir())))

    def test_inside_music_dir_is_allowed(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            target = _resolve_out_dir(str(base / "rock"), base)
            self.assertEqual(target, (base / "rock").resolve())

    def test_outside_music_dir_is_rejected(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw) / "music"
            base.mkdir()
            with self.assertRaises(ValidationError):
                _resolve_out_dir(str(Path(raw) / "other"), base)


if __name__ == "__main__":
    unittest.main()

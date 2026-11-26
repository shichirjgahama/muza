from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from muza.config import Settings
from muza.core.provider import ProviderError
from muza.providers.yandex import (
    DESKTOP_CLIENT,
    OAUTH_URL,
    YandexProvider,
    _cover,
    parse_link,
)

ITEM = {
    "id": 12345678,
    "title": "Karma Police",
    "durationMs": 261000,
    "position": 6,
    "artists": [{"name": "Radiohead"}],
    "albums": [
        {
            "title": "OK Computer",
            "year": 1997,
            "coverUri": "avatars.yandex.net/get-music-content/123/abc/%%",
        }
    ],
}


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class LinkTests(unittest.TestCase):
    def test_track_link(self):
        self.assertEqual(
            parse_link("https://music.yandex.ru/album/123/track/456"),
            ("track", "456", ""),
        )

    def test_album_link(self):
        self.assertEqual(
            parse_link("https://music.yandex.ru/album/123"), ("album", "123", "")
        )

    def test_playlist_link(self):
        self.assertEqual(
            parse_link("https://music.yandex.ru/users/ivan/playlists/7"),
            ("playlist", "7", "ivan"),
        )

    def test_playlist_uuid_link(self):
        self.assertEqual(
            parse_link(
                "https://music.yandex.ru/playlists/"
                "23ba72f2-6620-bf66-8dff-06071cf05eaa?utm_source=web"
            ),
            ("playlist", "23ba72f2-6620-bf66-8dff-06071cf05eaa", ""),
        )

    def test_not_a_yandex_link(self):
        self.assertIsNone(parse_link("https://vk.com/audio1_2"))
        self.assertIsNone(parse_link("просто запрос"))


class CoverTests(unittest.TestCase):
    def test_size_is_replaced(self):
        self.assertEqual(
            _cover("avatars.yandex.net/get-music-content/1/2/%%"),
            "https://avatars.yandex.net/get-music-content/1/2/400x400",
        )

    def test_missing_cover(self):
        self.assertIsNone(_cover(None))


class AvailabilityTests(unittest.TestCase):
    def test_without_token(self):
        ok, reason = YandexProvider.is_available(Settings(yandex_token=""))
        self.assertFalse(ok)
        self.assertIn("YANDEX_TOKEN", reason)
        self.assertIn(OAUTH_URL, reason)

    def test_with_token(self):
        ok, reason = YandexProvider.is_available(Settings(yandex_token="y0_X"))
        self.assertTrue(ok)
        self.assertEqual(reason, "")


class TrackMappingTests(unittest.TestCase):
    def setUp(self):
        self.provider = YandexProvider(Settings(yandex_token="y0_X"))

    def test_metadata_is_copied(self):
        track = self.provider._to_track(ITEM)
        self.assertEqual(track.provider, "yandex")
        self.assertEqual(track.provider_id, "12345678")
        self.assertEqual(track.key, "yandex:12345678")
        self.assertEqual(track.title, "Karma Police")
        self.assertEqual(track.artist, "Radiohead")
        self.assertEqual(track.album, "OK Computer")
        self.assertEqual(track.year, 1997)
        self.assertEqual(track.duration, 261)
        self.assertEqual(track.track_number, 6)
        self.assertEqual(track.ext, "mp3")

    def test_trackshort_is_unwrapped(self):
        short = {"id": "1", "track": ITEM}
        track = self.provider._to_track(short)
        self.assertEqual(track.title, "Karma Police")

    def test_unknown_title(self):
        track = self.provider._to_track({"id": 1})
        self.assertEqual(track.title, "Без названия")
        self.assertEqual(track.artist, "Unknown artist")


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.provider = YandexProvider(Settings(yandex_token="y0_X"))

    def test_search_uses_text_parameter_and_attaches_url(self):
        self.provider._get = MagicMock(
            return_value={"result": {"tracks": {"results": [ITEM]}}}
        )
        self.provider.download_url = MagicMock(return_value="https://cdn/x.mp3")

        tracks = self.provider.search("radiohead", limit=5)

        self.provider._get.assert_called_once_with(
            "/search", {"text": "radiohead", "type": "track", "page": 0}
        )
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0].stream_url, "https://cdn/x.mp3")

    def test_track_without_download_url_is_kept(self):
        self.provider._get = MagicMock(
            return_value={"result": {"tracks": {"results": [ITEM]}}}
        )
        self.provider.download_url = MagicMock(side_effect=ProviderError("нет"))

        tracks = self.provider.search("radiohead")

        self.assertEqual(len(tracks), 1)
        self.assertIsNone(tracks[0].stream_url)
        self.assertEqual(tracks[0].title, "Karma Police")


class FileInfoTests(unittest.TestCase):
    def setUp(self):
        self.provider = YandexProvider(Settings(yandex_token="y0_X"))

    def test_session_has_desktop_client_header(self):
        self.assertEqual(
            self.provider._session.headers["X-Yandex-Music-Client"], DESKTOP_CLIENT
        )

    def test_plain_mp3_url_is_returned(self):
        payload = {"downloadInfo": {"codec": "mp3", "urls": ["https://cdn/x.mp3"]}}
        self.provider._session.get = MagicMock(return_value=FakeResponse(payload))
        self.assertEqual(
            self.provider._file_info_url("1"), "https://cdn/x.mp3"
        )

    def test_result_wrapper_is_unwrapped(self):
        payload = {
            "result": {
                "downloadInfo": {
                    "codec": "mp3",
                    "bitrate": 320,
                    "transport": "raw",
                    "urls": ["https://cdn/x.mp3"],
                }
            }
        }
        self.provider._session.get = MagicMock(return_value=FakeResponse(payload))
        self.assertEqual(self.provider._file_info_url("1"), "https://cdn/x.mp3")

    def test_encrypted_file_is_skipped(self):
        payload = {
            "downloadInfo": {
                "codec": "mp3",
                "key": "secret",
                "urls": ["https://cdn/x.mp3"],
            }
        }
        self.provider._session.get = MagicMock(return_value=FakeResponse(payload))
        self.assertIsNone(self.provider._file_info_url("1"))

    def test_other_codec_is_skipped(self):
        payload = {"downloadInfo": {"codec": "flac", "urls": ["https://cdn/x.flac"]}}
        self.provider._session.get = MagicMock(return_value=FakeResponse(payload))
        self.assertIsNone(self.provider._file_info_url("1"))

    def test_request_contains_signature(self):
        payload = {"downloadInfo": {"codec": "mp3", "urls": ["https://cdn/x.mp3"]}}
        get = MagicMock(return_value=FakeResponse(payload))
        self.provider._session.get = get
        self.provider._file_info_url("42")

        params = get.call_args.kwargs["params"]
        self.assertEqual(params["trackId"], "42")
        self.assertEqual(params["codecs"], "mp3")
        self.assertEqual(params["transports"], "raw")
        self.assertEqual(
            get.call_args.kwargs["headers"]["X-Yandex-Music-Client"], DESKTOP_CLIENT
        )
        self.assertTrue(params["sign"])
        self.assertNotIn("=", params["sign"])


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.provider = YandexProvider(Settings(yandex_token="y0_X"))

    def test_album_is_read_from_volumes(self):
        payload = {
            "result": {
                "title": "Pablo Honey",
                "volumes": [[ITEM, {**ITEM, "id": 2, "title": "You"}]],
            }
        }
        self.provider._get = MagicMock(return_value=payload)
        with patch.object(self.provider, "_with_url", side_effect=lambda t: t):
            resolved = self.provider.resolve_collection(
                "https://music.yandex.ru/album/3389005", limit=1
            )

        self.assertEqual(resolved.kind, "album")
        self.assertEqual(resolved.title, "Pablo Honey")
        self.assertEqual(resolved.total, 2)
        self.assertEqual(len(resolved.tracks), 1)
        self.assertEqual(resolved.tracks[0].title, "Karma Police")
        self.provider._get.assert_called_once_with("/albums/3389005/with-tracks")

    def test_playlist_unwraps_trackshort(self):
        payload = {
            "result": {
                "title": "My list",
                "tracks": [{"id": "1", "track": ITEM}],
            }
        }
        self.provider._get = MagicMock(return_value=payload)
        with patch.object(self.provider, "_with_url", side_effect=lambda t: t):
            resolved = self.provider.resolve_collection(
                "https://music.yandex.ru/users/ivan/playlists/7"
            )

        self.assertEqual(resolved.kind, "playlist")
        self.assertEqual(resolved.title, "My list")
        self.assertEqual(resolved.total, 1)
        self.assertEqual(resolved.tracks[0].title, "Karma Police")

    def test_playlist_by_uuid_uses_playlist_endpoint(self):
        payload = {
            "result": {
                "title": "SUMMER VIBE",
                "tracks": [{"id": "1", "track": ITEM}],
            }
        }
        self.provider._get = MagicMock(return_value=payload)
        with patch.object(self.provider, "_with_url", side_effect=lambda t: t):
            resolved = self.provider.resolve_collection(
                "https://music.yandex.ru/playlists/"
                "23ba72f2-6620-bf66-8dff-06071cf05eaa"
            )

        self.assertEqual(resolved.title, "SUMMER VIBE")
        self.provider._get.assert_called_once_with(
            "/playlist/23ba72f2-6620-bf66-8dff-06071cf05eaa"
        )


class XmlResponse:
    def __init__(self, text: str) -> None:
        self.text = text

    def raise_for_status(self) -> None:
        return None


class LegacyUrlTests(unittest.TestCase):
    def setUp(self):
        self.provider = YandexProvider(Settings(yandex_token="y0_X"))

    def test_plain_download_info_builds_url(self):
        item = {"downloadInfoUrl": "https://storage.example/info"}
        xml = (
            "<download-info><host>mds.example</host>"
            "<path>/music/file.mp3</path><ts>abc</ts><s>def</s>"
            "</download-info>"
        )
        self.provider._get = MagicMock(return_value={"result": [item]})
        self.provider._session.get = MagicMock(return_value=XmlResponse(xml))

        self.assertEqual(
            self.provider._legacy_url("1"),
            "https://mds.example/music/file.mp3?ts=abc&sign=def",
        )

    def test_encrypted_download_info_is_refused(self):
        item = {"downloadInfoUrl": "https://storage.example/info"}
        xml = (
            "<download-info><host>mds.example</host>"
            "<path>/rmusic/U2FsdGVkX1abc/1</path>"
            "<ts>abc</ts><s>def</s></download-info>"
        )
        self.provider._get = MagicMock(return_value={"result": [item]})
        self.provider._session.get = MagicMock(return_value=XmlResponse(xml))

        with self.assertRaises(ProviderError):
            self.provider._legacy_url("1")


if __name__ == "__main__":
    unittest.main()

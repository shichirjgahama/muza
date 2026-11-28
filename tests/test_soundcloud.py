from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from muza import soundcloud_client
from muza.config import Settings
from muza.core.provider import ProviderError
from muza.downloader import Downloader
from muza.providers.soundcloud import (
    SoundCloudProvider,
    _cleanup_title,
    _cover,
    _pick_transcoding,
    parse_link,
)

ITEM = {
    "id": 123,
    "kind": "track",
    "title": "Creep",
    "duration": 238000,
    "artwork_url": "https://i1.sndcdn.com/artworks-abc-large.jpg",
    "permalink_url": "https://soundcloud.com/radiohead/creep",
    "user": {
        "username": "Radiohead",
        "avatar_url": "https://i1.sndcdn.com/avatars-x-large.jpg",
    },
    "streamable": True,
    "policy": "ALLOW",
    "track_authorization": "auth-token",
    "media": {
        "transcodings": [
            {
                "preset": "aac_96k",
                "url": "https://api-v2.soundcloud.com/media/1/stream/hls",
                "format": {"protocol": "hls", "mime_type": "audio/mp4"},
            },
            {
                "preset": "aac_160k",
                "url": "https://api-v2.soundcloud.com/media/2/stream/hls",
                "format": {"protocol": "hls", "mime_type": "audio/mp4"},
            },
            {
                "preset": "abr_sq",
                "url": "https://api-v2.soundcloud.com/media/3/stream/hls",
                "format": {"protocol": "hls", "mime_type": "audio/mpegurl"},
            },
        ]
    },
}


def provider() -> SoundCloudProvider:
    instance = SoundCloudProvider(Settings(soundcloud_client_id="cid"))
    instance._client_id = "cid"
    return instance


class LinkTests(unittest.TestCase):
    def test_track_link_is_normalized(self):
        self.assertEqual(
            parse_link("https://soundcloud.com/radiohead/creep?si=abc"),
            ("track", "https://soundcloud.com/radiohead/creep"),
        )

    def test_mobile_link(self):
        self.assertEqual(
            parse_link("https://m.soundcloud.com/radiohead/creep"),
            ("track", "https://soundcloud.com/radiohead/creep"),
        )

    def test_set_link(self):
        self.assertEqual(
            parse_link("https://soundcloud.com/user/sets/mix-2024"),
            ("set", "https://soundcloud.com/user/sets/mix-2024"),
        )

    def test_profile_section_is_not_a_track(self):
        self.assertIsNone(parse_link("https://soundcloud.com/user/likes"))

    def test_other_site(self):
        self.assertIsNone(parse_link("https://vk.com/audio1_2"))
        self.assertIsNone(parse_link("просто запрос"))


class CoverTests(unittest.TestCase):
    def test_size_is_replaced(self):
        self.assertEqual(
            _cover("https://i1.sndcdn.com/artworks-abc-large.jpg"),
            "https://i1.sndcdn.com/artworks-abc-t500x500.jpg",
        )

    def test_missing_cover(self):
        self.assertIsNone(_cover(None))


class TitleTests(unittest.TestCase):
    def test_artist_is_removed_from_title(self):
        self.assertEqual(_cleanup_title("Radiohead - Creep", "Radiohead", None), "Creep")

    def test_album_is_removed_too(self):
        self.assertEqual(
            _cleanup_title("Radiohead - OK Computer - Creep", "Radiohead", "OK Computer"),
            "Creep",
        )

    def test_unrelated_title_is_kept(self):
        self.assertEqual(
            _cleanup_title("A - Radiohead - Creep", "Z", None),
            "A - Radiohead - Creep",
        )


class TranscodingTests(unittest.TestCase):
    def test_highest_aac_is_selected(self):
        chosen = _pick_transcoding(ITEM["media"]["transcodings"])
        self.assertEqual(chosen["preset"], "aac_160k")

    def test_mp3_only_is_skipped(self):
        transcodings = [
            {"preset": "abr_sq", "url": "https://api-v2.soundcloud.com/x"}
        ]
        self.assertIsNone(_pick_transcoding(transcodings))

    def test_empty_list(self):
        self.assertIsNone(_pick_transcoding([]))


class TrackMappingTests(unittest.TestCase):
    def test_metadata_and_stream(self):
        track = provider()._to_track(ITEM)
        self.assertEqual(track.provider, "soundcloud")
        self.assertEqual(track.provider_id, "123")
        self.assertEqual(track.key, "soundcloud:123")
        self.assertEqual(track.title, "Creep")
        self.assertEqual(track.artist, "Radiohead")
        self.assertEqual(track.duration, 238)
        self.assertEqual(
            track.cover_url, "https://i1.sndcdn.com/artworks-abc-t500x500.jpg"
        )
        self.assertEqual(track.page_url, "https://soundcloud.com/radiohead/creep")
        self.assertEqual(track.ext, "m4a")
        self.assertTrue(track.is_hls)
        self.assertIn("client_id=cid", track.stream_url)
        self.assertIn("track_authorization=auth-token", track.stream_url)
        self.assertIn("/media/2/stream/hls", track.stream_url)

    def test_publisher_metadata_is_preferred(self):
        item = {
            **ITEM,
            "title": "Radiohead - Creep",
            "publisher_metadata": {
                "artist": "Radiohead",
                "album_title": "Pablo Honey",
            },
            "created_at": "1993-02-22T00:00:00Z",
        }
        track = provider()._to_track(item)
        self.assertEqual(track.artist, "Radiohead")
        self.assertEqual(track.title, "Creep")
        self.assertEqual(track.album, "Pablo Honey")
        self.assertEqual(track.year, 1993)

    def test_unstreamable_track_has_no_url(self):
        track = provider()._to_track({**ITEM, "streamable": False})
        self.assertIsNone(track.stream_url)
        self.assertFalse(track.is_hls)

    def test_blocked_track_has_no_url(self):
        track = provider()._to_track({**ITEM, "policy": "BLOCK"})
        self.assertIsNone(track.stream_url)

    def test_missing_title_and_user(self):
        track = provider()._to_track({"id": 1})
        self.assertEqual(track.title, "Без названия")
        self.assertEqual(track.artist, "Unknown artist")
        self.assertIsNone(track.stream_url)


class SearchTests(unittest.TestCase):
    def test_search_uses_api_v2(self):
        instance = provider()
        instance._get = MagicMock(return_value={"collection": [ITEM]})

        tracks = instance.search("radiohead", limit=5)

        instance._get.assert_called_once_with(
            "/search/tracks", {"q": "radiohead", "limit": 5}
        )
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0].title, "Creep")

    def test_track_link_is_resolved_not_searched(self):
        instance = provider()
        instance.resolve = MagicMock(return_value=instance._to_track(ITEM))

        tracks = instance.search("https://soundcloud.com/radiohead/creep")

        self.assertEqual(len(tracks), 1)
        instance.resolve.assert_called_once_with(
            "https://soundcloud.com/radiohead/creep"
        )

    def test_resolve_uses_resolve_endpoint(self):
        instance = provider()
        instance._get = MagicMock(return_value=ITEM)

        track = instance.resolve("https://soundcloud.com/radiohead/creep?si=x")

        instance._get.assert_called_once_with(
            "/resolve", {"url": "https://soundcloud.com/radiohead/creep"}
        )
        self.assertEqual(track.provider_id, "123")

    def test_resolve_ignores_set_link(self):
        instance = provider()
        self.assertIsNone(instance.resolve("https://soundcloud.com/user/sets/mix"))


class CollectionTests(unittest.TestCase):
    def test_stub_tracks_are_hydrated(self):
        instance = provider()
        stub = {"id": 5, "kind": "track", "policy": "ALLOW"}
        full = {**ITEM, "id": 5, "title": "Hydrated"}
        instance._get = MagicMock(
            return_value={"kind": "playlist", "title": "Mix", "tracks": [stub]}
        )
        instance._json = MagicMock(return_value=[full])

        resolved = instance.resolve_collection(
            "https://soundcloud.com/user/sets/mix", limit=3
        )

        instance._json.assert_called_once_with("/tracks", {"ids": "5"})
        self.assertEqual(resolved.tracks[0].title, "Hydrated")
        self.assertTrue(resolved.tracks[0].is_hls)

    def test_hydration_failure_keeps_stub(self):
        instance = provider()
        stub = {"id": 5, "kind": "track", "policy": "ALLOW"}
        instance._get = MagicMock(
            return_value={"kind": "playlist", "title": "Mix", "tracks": [stub]}
        )
        instance._json = MagicMock(side_effect=ProviderError("network"))

        resolved = instance.resolve_collection(
            "https://soundcloud.com/user/sets/mix", limit=3
        )

        self.assertEqual(len(resolved.tracks), 1)
        self.assertEqual(resolved.tracks[0].title, "Без названия")
        self.assertIsNone(resolved.tracks[0].stream_url)

    def test_set_is_paginated(self):
        instance = provider()
        instance._get = MagicMock(
            return_value={
                "kind": "playlist",
                "title": "Mix",
                "tracks": [ITEM, {**ITEM, "id": 2, "title": "You"}],
            }
        )

        resolved = instance.resolve_collection(
            "https://soundcloud.com/user/sets/mix", limit=1, offset=1
        )

        self.assertEqual(resolved.kind, "playlist")
        self.assertEqual(resolved.title, "Mix")
        self.assertEqual(resolved.total, 2)
        self.assertEqual(len(resolved.tracks), 1)
        self.assertEqual(resolved.tracks[0].title, "You")
        self.assertEqual(resolved.next_offset, 2)

    def test_track_collection(self):
        instance = provider()
        instance.resolve = MagicMock(return_value=instance._to_track(ITEM))

        resolved = instance.resolve_collection(
            "https://soundcloud.com/radiohead/creep"
        )

        self.assertEqual(resolved.kind, "track")
        self.assertEqual(resolved.total, 1)
        self.assertEqual(resolved.next_offset, 1)


class ClientIdTests(unittest.TestCase):
    HTML = (
        '<script id="__NEXT_DATA__" type="application/json">'
        '{"runtimeConfig":{"clientId":"NextDataClientId123456"}}'
        "</script>"
    )

    def test_next_data_is_parsed(self):
        self.assertEqual(
            soundcloud_client.parse_next_data(self.HTML), "NextDataClientId123456"
        )

    def test_next_data_missing(self):
        self.assertIsNone(soundcloud_client.parse_next_data("<html></html>"))

    def test_asset_is_parsed(self):
        script = 'var cfg={client_id:"AssetClientId123456789"};'
        self.assertEqual(
            soundcloud_client.parse_asset(script), "AssetClientId123456789"
        )

    def test_override_is_validated_and_cached(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "client.txt"
            with patch.object(soundcloud_client, "validate", return_value=True):
                found = soundcloud_client.discover(
                    MagicMock(), cache_path=cache, override="OverrideClient123456"
                )
            self.assertEqual(found, "OverrideClient123456")
            self.assertEqual(cache.read_text(encoding="utf-8"), "OverrideClient123456")

    def test_bad_override_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(soundcloud_client, "validate", return_value=False):
                with self.assertRaises(soundcloud_client.ClientIdError):
                    soundcloud_client.discover(
                        MagicMock(),
                        cache_path=Path(tmp) / "client.txt",
                        override="BadClient",
                    )

    def test_cached_value_is_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "client.txt"
            cache.write_text("CachedClientId123456", encoding="utf-8")
            with patch.object(soundcloud_client, "validate", return_value=True), patch.object(
                soundcloud_client, "_from_mobile"
            ) as mobile:
                found = soundcloud_client.discover(MagicMock(), cache_path=cache)
            self.assertEqual(found, "CachedClientId123456")
            mobile.assert_not_called()

    def test_mobile_page_is_used_when_cache_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "client.txt"
            with patch.object(
                soundcloud_client, "_from_mobile", return_value="MobileClient123456"
            ), patch.object(soundcloud_client, "validate", return_value=True):
                found = soundcloud_client.discover(MagicMock(), cache_path=cache)
            self.assertEqual(found, "MobileClient123456")
            self.assertEqual(cache.read_text(encoding="utf-8"), "MobileClient123456")


class DownloaderRoutingTests(unittest.TestCase):
    def test_is_hls_flag_routes_to_hls(self):
        downloader = Downloader(MagicMock(), MagicMock())
        downloader._attempt_hls = MagicMock(return_value="hls")
        track = provider()._to_track(ITEM)

        result = downloader._attempt(track, Path("."), force=False)

        self.assertEqual(result, "hls")
        downloader._attempt_hls.assert_called_once_with(track, Path("."), False)


if __name__ == "__main__":
    unittest.main()

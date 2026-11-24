from __future__ import annotations

import unittest
from unittest.mock import patch

from muza.config import Settings
from muza.providers.vk import VKProvider, _artists, _cover_url
from muza.vk_links import parse


ITEM = {
    "artist": "Radiohead",
    "id": 456775490,
    "owner_id": 474499233,
    "title": "Creep",
    "duration": 239,
    "url": "https://psv4.vkuseraudio.net/s/v1/amp2/abc.mp3?siren=1",
    "is_licensed": True,
    "album": {
        "id": 1203769,
        "title": "Pablo Honey",
        "owner_id": -2000203769,
        "thumb": {
            "photo_34": "https://sun.example/34.jpg",
            "photo_68": "https://sun.example/68.jpg",
            "photo_600": "https://sun.example/600.jpg",
        },
    },
}


class ArtistsTests(unittest.TestCase):
    def test_main_artists_win_over_string(self):
        item = {**ITEM, "main_artists": [{"name": "Daft Punk"}, {"name": "Pharrell"}]}
        self.assertEqual(_artists(item), ["Daft Punk", "Pharrell"])

    def test_falls_back_to_artist_string(self):
        self.assertEqual(_artists(ITEM), ["Radiohead"])

    def test_empty_artist_is_not_a_name(self):
        self.assertEqual(_artists({"artist": "   "}), [])


class CoverTests(unittest.TestCase):
    def test_picks_largest_photo(self):
        self.assertEqual(_cover_url(ITEM["album"]), "https://sun.example/600.jpg")

    def test_missing_thumb(self):
        self.assertIsNone(_cover_url({}))
        self.assertIsNone(_cover_url({"thumb": None}))


class TrackMappingTests(unittest.TestCase):
    def setUp(self):
        self.provider = VKProvider(Settings())

    def test_key_and_page_url(self):
        track = self.provider._to_track(ITEM)
        self.assertEqual(track.provider, "vk")
        self.assertEqual(track.provider_id, "474499233_456775490")
        self.assertEqual(track.key, "vk:474499233_456775490")
        self.assertEqual(track.page_url, "https://vk.com/audio474499233_456775490")

    def test_metadata_is_copied(self):
        track = self.provider._to_track(ITEM)
        self.assertEqual(track.title, "Creep")
        self.assertEqual(track.artist, "Radiohead")
        self.assertEqual(track.album, "Pablo Honey")
        self.assertEqual(track.duration, 239)
        self.assertEqual(track.duration_str, "3:59")
        self.assertEqual(track.cover_url, "https://sun.example/600.jpg")

    def test_stream_url_is_kept_as_is(self):
        track = self.provider._to_track(ITEM)
        self.assertEqual(track.stream_url, ITEM["url"])
        self.assertEqual(track.ext, "mp3")

    def test_item_without_url_is_dropped(self):
        broken = {**ITEM, "url": ""}
        self.assertFalse(self.provider._to_track(broken).stream_url)


class PaginationTests(unittest.TestCase):
    def setUp(self):
        self.provider = VKProvider(Settings())
        self.ref = parse("https://vk.ru/music/playlist/331822730_109_bf23")

    def test_pages_are_collected_until_limit(self):
        first = {**ITEM, "id": 1}
        second = {**ITEM, "id": 2}
        third = {**ITEM, "id": 3}
        pages = [([first, second], 3), ([third], 3)]

        with patch.object(self.provider, "_page", side_effect=pages) as page:
            tracks, total, next_offset = self.provider.playlist_tracks(
                self.ref, limit=3
            )

        self.assertEqual(len(tracks), 3)
        self.assertEqual(total, 3)
        self.assertEqual(next_offset, 3)
        offsets = [call.args[1] for call in page.call_args_list]
        sizes = [call.args[2] for call in page.call_args_list]
        self.assertEqual(offsets, [0, 2])
        self.assertEqual(sizes, [3, 1])

    def test_offset_is_respected(self):
        with patch.object(self.provider, "_page", return_value=([ITEM], 1754)) as page:
            tracks, total, next_offset = self.provider.my_music(limit=1, offset=10)

        self.assertEqual(len(tracks), 1)
        self.assertEqual(total, 1754)
        self.assertEqual(next_offset, 11)
        self.assertEqual(page.call_args.args[1], 10)

    def test_tracks_without_stream_url_are_skipped_but_offset_moves(self):
        broken = {**ITEM, "url": ""}
        with patch.object(
            self.provider, "_page", return_value=([broken, ITEM], 2)
        ):
            tracks, total, next_offset = self.provider.my_music(limit=2)
        self.assertEqual(len(tracks), 1)
        self.assertEqual(total, 2)

        self.assertEqual(next_offset, 2)


class ResolveRefTests(unittest.TestCase):
    def setUp(self):
        self.provider = VKProvider(Settings())

    def test_track_ref_uses_get_by_id(self):
        from muza.core.models import Track

        ref = parse("https://vk.ru/audio331822730_456244856_260f2b12f1f6af99ac")
        track = Track(provider="vk", provider_id="1", title="ON MY OWN")
        with patch.object(self.provider, "get_track", return_value=track) as get:
            result = self.provider.resolve_ref(ref)
        get.assert_called_once_with(ref)
        self.assertEqual(result.kind, "track")
        self.assertEqual(result.tracks, [track])
        self.assertEqual(result.title, "ON MY OWN")
        self.assertEqual(result.total, 1)

    def test_playlist_ref_reads_title_and_tracks(self):
        ref = parse("https://vk.ru/music/playlist/331822730_109_bf23")
        with patch.object(
            self.provider, "playlist_info", return_value={"title": "look at me"}
        ), patch.object(
            self.provider, "playlist_tracks", return_value=([], 11, 11)
        ) as tracks:
            result = self.provider.resolve_ref(ref, limit=5)

        self.assertEqual(result.kind, "playlist")
        self.assertEqual(result.title, "look at me")
        self.assertEqual(result.total, 11)
        tracks.assert_called_once_with(ref, limit=5, offset=0)


if __name__ == "__main__":
    unittest.main()

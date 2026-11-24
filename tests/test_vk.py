from __future__ import annotations

import unittest

from muza.config import Settings
from muza.providers.vk import VKProvider, _artists, _cover_url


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


if __name__ == "__main__":
    unittest.main()

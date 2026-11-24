from __future__ import annotations

import unittest

from muza.vk_links import parse


class LinkTests(unittest.TestCase):
    def test_track_link_with_key(self):
        ref = parse("https://vk.ru/audio331822730_456244856_260f2b12f1f6af99ac")
        self.assertEqual(ref.kind, "track")
        self.assertEqual(ref.owner_id, 331822730)
        self.assertEqual(ref.item_id, 456244856)
        self.assertEqual(ref.access_key, "260f2b12f1f6af99ac")
        self.assertEqual(
            ref.audios_param, "331822730_456244856_260f2b12f1f6af99ac"
        )

    def test_track_link_without_scheme(self):
        ref = parse("vk.com/audio474499233_456775490")
        self.assertEqual(ref.kind, "track")
        self.assertEqual(ref.owner_id, 474499233)
        self.assertIsNone(ref.access_key)

    def test_group_track_has_negative_owner(self):
        ref = parse("https://vk.com/audio-2000203769_123_abc123def")
        self.assertEqual(ref.owner_id, -2000203769)

    def test_playlist_link(self):
        ref = parse(
            "https://vk.ru/music/playlist/331822730_109_bf235cfc6dfd4356c0"
        )
        self.assertEqual(ref.kind, "playlist")
        self.assertEqual(ref.owner_id, 331822730)
        self.assertEqual(ref.item_id, 109)
        self.assertEqual(ref.access_key, "bf235cfc6dfd4356c0")

    def test_album_link(self):
        ref = parse("https://vk.com/music/album/-2000203769_1203769_5a8b4542")
        self.assertEqual(ref.kind, "playlist")
        self.assertEqual(ref.owner_id, -2000203769)
        self.assertEqual(ref.item_id, 1203769)

    def test_z_parameter_track(self):
        ref = parse("https://vk.com/audio?z=audio_474499233_456775490")
        self.assertEqual(ref.kind, "track")
        self.assertEqual(ref.item_id, 456775490)

    def test_z_parameter_playlist(self):
        ref = parse("https://vk.com/audio?z=audio_playlist-2000_109_abc123de")
        self.assertEqual(ref.kind, "playlist")
        self.assertEqual(ref.owner_id, -2000)

    def test_my_music_link(self):
        self.assertEqual(parse("https://vk.com/audio").kind, "my")
        self.assertEqual(parse("https://vk.ru/music").kind, "my")

    def test_bare_ids_need_explicit_kind(self):
        self.assertIsNone(parse("331822730_109_bf235cfc6dfd4356c0"))
        ref = parse("331822730_109_bf235cfc6dfd4356c0", kind="playlist")
        self.assertEqual(ref.kind, "playlist")
        self.assertEqual(ref.item_id, 109)

    def test_not_a_vk_link(self):
        self.assertIsNone(parse("radiohead creep"))
        self.assertIsNone(parse("https://youtube.com/watch?v=1"))
        self.assertIsNone(parse(""))


if __name__ == "__main__":
    unittest.main()

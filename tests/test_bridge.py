from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from muza.config import Settings
from muza.core.models import Track
from muza.desktop import bridge


def _track(provider: str = "vk", ident: str = "1") -> Track:
    return Track(
        provider=provider,
        provider_id=ident,
        title="ON MY OWN",
        artists=["void", "BABY BOI"],
        album="Test album",
        duration=144,
        cover_url="https://sun.example/600.jpg",
        stream_url="https://cdn.example/song.mp3",
    )


class BridgeTests(unittest.TestCase):
    def setUp(self):
        bridge.clear()

    def tearDown(self):
        bridge.clear()

    def test_track_becomes_player_dict(self):
        item = bridge._register(_track())
        self.assertEqual(item["title"], "ON MY OWN")
        self.assertEqual(item["artist"], "[vk] void, BABY BOI")
        self.assertEqual(item["cover"], "https://sun.example/600.jpg")
        self.assertEqual(item["duration"], 144)
        self.assertIsInstance(item["artist_id"], int)
        self.assertTrue(item["id"].startswith("mz"))
        self.assertTrue(bridge.has(item))

    def test_deezer_track_has_no_source_prefix(self):
        item = bridge._register(_track("deezer"))
        self.assertEqual(item["artist"], "void, BABY BOI")

    def test_same_track_keeps_same_id(self):
        first = bridge._register(_track())
        second = bridge._register(_track())
        self.assertEqual(first["id"], second["id"])

    def test_yandex_collection_registers_tracks(self):
        from types import SimpleNamespace

        class Fake:
            def __init__(self, settings):
                pass

            def resolve_collection(self, ident, limit=150, offset=0):
                self.offset = offset
                return SimpleNamespace(
                    tracks=[_track("yandex", "7")],
                    total=12,
                    title="OK Computer",
                    kind="album",
                    next_offset=offset + 1,
                )

        fake = Fake(Settings())
        with patch("muza.providers.yandex.YandexProvider", return_value=fake):
            result = bridge.yandex_collection(
                "https://music.yandex.ru/album/1", limit=1, offset=3
            )

        self.assertEqual(fake.offset, 3)
        self.assertEqual(result["next_offset"], 4)
        self.assertEqual(result["title"], "OK Computer")
        self.assertEqual(result["total"], 12)
        self.assertEqual(result["data"][0]["artist"], "[yandex] void, BABY BOI")

    def test_unknown_track_is_not_ours(self):
        self.assertFalse(bridge.has({"id": "nope"}))

    def test_search_uses_registry_and_deduplicates(self):
        other = Track(
            provider="vk",
            provider_id="2",
            title="OTHER",
            artists=["Someone"],
            stream_url="https://cdn.example/other.mp3",
        )

        class FakeProvider:
            def search(self, query, limit=10):
                return [_track("vk", "1"), _track("vk", "1"), other]

        with patch.object(bridge, "available_providers", return_value={"vk": object}), patch.object(
            bridge, "create_provider", return_value=FakeProvider()
        ):
            result = bridge.api("/search", q="test", limit=5)

        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["data"]), 2)

    def test_vk_link_is_resolved(self):
        class FakeProvider:
            def resolve_ref(self, ref, limit=100):
                return type(
                    "R",
                    (),
                    {"tracks": [_track("vk", "9")], "title": "ON MY OWN", "total": 1},
                )()

        with patch.object(bridge, "available_providers", return_value={"vk": object}), patch.object(
            bridge, "create_provider", return_value=FakeProvider()
        ):
            result = bridge.api(
                "/search", q="https://vk.ru/audio331822730_456244856_260f2b12f1f6af99ac"
            )

        self.assertEqual(result["total"], 1)
        self.assertEqual(result["warning"], "VK: ON MY OWN, 1 треков")

    def test_search_respects_selected_sources(self):
        class Fake:
            def __init__(self, provider):
                self.provider = provider

            def search(self, query, limit=10):
                return [_track(self.provider, self.provider)]

        def create(name, settings):
            return Fake(name)

        with patch.object(
            bridge,
            "available_providers",
            return_value={"vk": object, "deezer": object},
        ), patch.object(bridge, "create_provider", side_effect=create):
            result = bridge.api("/search", q="test", providers="vk")

        self.assertEqual(result["total"], 1)
        self.assertIn("[vk]", result["data"][0]["artist"])

    def test_sources_are_exposed_for_checkboxes(self):
        env = {
            "VK_TOKEN": "vk1.a.test",
            "JAMENDO_CLIENT_ID": "",
            "MUZA_YOUTUBE_ENABLED": "0",
        }
        with patch.dict(os.environ, env):
            result = bridge.sources()
        names = {item["name"] for item in result}
        self.assertIn("vk", names)
        self.assertNotIn("youtube", names)
        self.assertNotIn("jamendo", names)

    def test_yandex_link_search_returns_collection(self):
        result = {
            "data": [bridge._register(_track("yandex", "8"))],
            "total": 367,
            "title": "SUMMER VIBE",
            "kind": "playlist",
            "provider": "yandex",
            "next_offset": 150,
            "error": None,
        }
        with patch.object(bridge, "yandex_collection", return_value=result):
            reply = bridge.api(
                "/search",
                q="https://music.yandex.ru/playlists/"
                "23ba72f2-6620-bf66-8dff-06071cf05eaa",
                providers=["yandex"],
            )

        self.assertEqual(reply["collection"]["title"], "SUMMER VIBE")
        self.assertEqual(reply["collection"]["total"], 367)
        self.assertEqual(reply["next_offset"], 150)

    def test_yandex_source_appears_with_token(self):
        with patch.dict(os.environ, {"YANDEX_TOKEN": "y0_X"}):
            names = {item["name"] for item in bridge.sources()}
        self.assertIn("yandex", names)

    def test_vk_my_endpoint(self):
        class Fake:
            def my_music(self, limit=150, offset=0):
                return ([_track("vk", "1")], 1754, 150)

        with patch.object(bridge, "_vk_provider", return_value=Fake()):
            result = bridge.api("/vk/my", limit=150)
        self.assertEqual(result["total"], 1754)
        self.assertEqual(result["next_offset"], 150)
        self.assertEqual(len(result["data"]), 1)

    def test_vk_playlists_endpoint(self):
        class Fake:
            def current_user_id(self):
                return 331822730

            def playlists(self, owner, limit=50, offset=0):
                return [
                    {
                        "owner_id": owner,
                        "id": 109,
                        "access_key": "bf235cfc6dfd4356c0",
                        "title": "look at me",
                        "count": 11,
                    }
                ]

        with patch.object(bridge, "_vk_provider", return_value=Fake()):
            result = bridge.api("/vk/playlists")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["data"][0]["id"], "331822730_109_bf235cfc6dfd4356c0")

    def test_register_raw_deezer_track(self):
        raw = {
            "id": 123,
            "title": "Song",
            "artist": {"name": "Band", "id": 7},
            "album": {"title": "Album", "cover_medium": "https://img.example/1.jpg"},
            "duration": 100,
            "preview": "https://audio.example/preview.mp3",
        }
        item = bridge.register_raw(raw)
        self.assertEqual(item["id"], "dz123")
        self.assertEqual(item["artist"], "Band")
        self.assertEqual(item["cover"], "https://img.example/1.jpg")
        self.assertTrue(bridge.has(item))

    def test_download_uses_readable_filename(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace

        item = bridge._register(_track())
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            source = out / "ON MY OWN.mp3"
            source.write_bytes(b"x")
            result = SimpleNamespace(ok=True, path=source)
            with patch.object(bridge, "Downloader") as downloader, patch.object(
                bridge, "History"
            ):
                downloader.return_value.download.return_value = [result]
                target = bridge.download_track(item, out)

            self.assertIn("void, BABY BOI", target.name)
            self.assertTrue(target.name.endswith(".mp3"))
            self.assertFalse(target.name.startswith("mz"))
            self.assertTrue(target.exists())


if __name__ == "__main__":
    unittest.main()

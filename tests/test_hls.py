from __future__ import annotations

import unittest
from unittest.mock import patch

from muza.audio import hls

MASTER = """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=64000,CODECS="mp4a.40.2"
low/index.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=256000,CODECS="mp4a.40.2"
high/index.m3u8
"""

MEDIA = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:10
#EXT-X-MEDIA-SEQUENCE:7
#EXTINF:9.9,
seg0.ts
#EXTINF:9.9,
seg1.ts
#EXT-X-ENDLIST
"""

ENCRYPTED = """#EXTM3U
#EXT-X-KEY:METHOD=AES-128,URI="/keys/k1.bin",IV=0x000102030405060708090A0B0C0D0E0F
#EXTINF:4,
seg0.ts
"""

FMP4 = """#EXTM3U
#EXT-X-MAP:URI="init.mp4"
#EXTINF:4,
seg0.m4s
#EXTINF:4,
seg1.m4s
"""

BYTERANGE = """#EXTM3U
#EXTINF:10,
#EXT-X-BYTERANGE:1000@0
all.ts
#EXTINF:10,
#EXT-X-BYTERANGE:4000
all.ts
"""


class MasterPlaylistTests(unittest.TestCase):
    def test_variants_are_parsed(self):
        playlist = hls.parse_media_playlist(MASTER, "https://cdn.example/media/master.m3u8")
        self.assertEqual(len(playlist.variants), 2)
        self.assertEqual(playlist.segments, [])

    def test_variants_are_absolute(self):
        playlist = hls.parse_media_playlist(MASTER, "https://cdn.example/media/master.m3u8")
        urls = [url for _, url in playlist.variants]
        self.assertIn("https://cdn.example/media/high/index.m3u8", urls)


class MediaPlaylistTests(unittest.TestCase):
    def test_segments_and_sequence(self):
        playlist = hls.parse_media_playlist(MEDIA, "https://cdn.example/a/index.m3u8")
        self.assertEqual(len(playlist.segments), 2)
        self.assertEqual(playlist.segments[0].url, "https://cdn.example/a/seg0.ts")
        self.assertEqual(playlist.segments[1].url, "https://cdn.example/a/seg1.ts")
        self.assertFalse(playlist.is_fmp4)
        self.assertEqual(playlist.extension, "ts")

    def test_iv_defaults_to_media_sequence(self):
        playlist = hls.parse_media_playlist(MEDIA, "https://cdn.example/a/index.m3u8")
        self.assertEqual(playlist.segments[0].iv, (7).to_bytes(16, "big"))
        self.assertEqual(playlist.segments[1].iv, (8).to_bytes(16, "big"))

    def test_relative_key_url_is_resolved(self):
        playlist = hls.parse_media_playlist(ENCRYPTED, "https://cdn.example/a/index.m3u8")
        segment = playlist.segments[0]
        self.assertEqual(segment.key_url, "https://cdn.example/keys/k1.bin")
        self.assertEqual(segment.iv, bytes(range(16)))

    def test_fmp4_detected_via_map(self):
        playlist = hls.parse_media_playlist(FMP4, "https://cdn.example/a/index.m3u8")
        self.assertTrue(playlist.is_fmp4)
        self.assertEqual(playlist.extension, "m4a")
        self.assertIsNotNone(playlist.init_segment)
        self.assertEqual(playlist.init_segment.url, "https://cdn.example/a/init.mp4")
        self.assertEqual(len(playlist.segments), 2)

    def test_byterange_with_and_without_offset(self):
        playlist = hls.parse_media_playlist(BYTERANGE, "https://cdn.example/a/index.m3u8")
        self.assertEqual(playlist.segments[0].byte_range, (0, 999))

        self.assertEqual(playlist.segments[1].byte_range, (1000, 4999))

    def test_unsupported_encryption_is_rejected(self):
        text = "#EXTM3U\n#EXT-X-KEY:METHOD=SAMPLE-AES,URI=\"k\"\n#EXTINF:1,\ns.ts\n"
        with self.assertRaises(hls.HlsError):
            hls.parse_media_playlist(text, "https://cdn.example/i.m3u8")


class IsHlsTests(unittest.TestCase):
    def test_detects_m3u8(self):
        self.assertTrue(hls.is_hls("https://vk.com/audio/x/index.m3u8?extra=1"))
        self.assertFalse(hls.is_hls("https://cdn.example/song.mp3"))


class JsonLocatorTests(unittest.TestCase):
    def test_json_locator_is_followed(self):
        calls = []

        def fake_text(session, url, timeout):
            calls.append(url)
            if len(calls) == 1:
                return '{"url": "https://cdn.example/real/index.m3u8"}'
            return MEDIA

        with patch.object(hls, "_text", side_effect=fake_text):
            playlist = hls.load("https://api.example/media/stream/hls", None)

        self.assertEqual(calls[1], "https://cdn.example/real/index.m3u8")
        self.assertEqual(len(playlist.segments), 2)

    def test_json_without_url_is_rejected(self):
        with patch.object(hls, "_text", return_value="{}"), self.assertRaises(
            hls.HlsError
        ):
            hls.load("https://api.example/media/stream/hls", None)


@unittest.skipUnless(hls.Cipher, "нужен пакет cryptography")
class DecryptTests(unittest.TestCase):
    def _encrypt(self, payload: bytes, key: bytes, iv: bytes, pad: bool) -> bytes:
        from cryptography.hazmat.primitives import padding
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

        data = payload
        if pad:
            padder = padding.PKCS7(128).padder()
            data = padder.update(payload) + padder.finalize()
        encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        return encryptor.update(data) + encryptor.finalize()

    def test_aes128_pkcs7_roundtrip(self):
        key, iv = bytes(range(16)), bytes(range(16, 32))
        payload = b"hls segment payload " * 5
        ciphertext = self._encrypt(payload, key, iv, pad=True)
        self.assertEqual(hls._decrypt(ciphertext, key, iv), payload)

    def test_aes128_without_padding_is_kept_intact(self):
        key, iv = bytes(range(16)), bytes(range(16, 32))
        payload = b"0123456789abcdef" * 2
        ciphertext = self._encrypt(payload, key, iv, pad=False)
        self.assertEqual(hls._decrypt(ciphertext, key, iv), payload)


if __name__ == "__main__":
    unittest.main()

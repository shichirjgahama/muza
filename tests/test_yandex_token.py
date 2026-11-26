from __future__ import annotations

import unittest

from muza.yandex_token import YandexToken, YandexTokenError, parse, parse_safe

REDIRECT = (
    "https://music.yandex.ru/#access_token=y0_AgAAAAB-123_xyz"
    "&token_type=bearer&expires_in=31536000"
)


class ParseTests(unittest.TestCase):
    def test_full_redirect_url(self):
        token = parse(REDIRECT)
        self.assertEqual(token.value, "y0_AgAAAAB-123_xyz")
        self.assertEqual(token.expires_in, 31536000)
        self.assertEqual(token.lifetime, "8760 ч")

    def test_bare_token(self):
        self.assertEqual(parse("  y0_AgAAAAB  ").value, "y0_AgAAAAB")

    def test_quoted_token(self):
        self.assertEqual(parse('"y0_AgAAAAB"').value, "y0_AgAAAAB")

    def test_query_string_without_fragment(self):
        token = parse("https://music.yandex.ru/?access_token=y0_Q&expires_in=3600")
        self.assertEqual(token.value, "y0_Q")
        self.assertEqual(token.expires_in, 3600)

    def test_env_line(self):
        self.assertEqual(parse("YANDEX_TOKEN=y0_ENV").value, "y0_ENV")
        self.assertEqual(parse("YANDEX_MUSIC_TOKEN=y0_ENV2").value, "y0_ENV2")

    def test_token_without_expiry(self):
        token = parse("y0_X")
        self.assertIsNone(token.expires_in)
        self.assertEqual(token.lifetime, "без срока")

    def test_empty(self):
        self.assertEqual(parse(""), YandexToken(""))
        self.assertEqual(parse(None), YandexToken(""))
        self.assertEqual(parse("   ").value, "")

    def test_url_without_token_is_an_error(self):
        with self.assertRaises(YandexTokenError):
            parse("https://oauth.yandex.ru/authorize#error=access_denied")

    def test_parse_safe_never_raises(self):
        self.assertEqual(parse_safe("https://oauth.yandex.ru/authorize").value, "")


if __name__ == "__main__":
    unittest.main()

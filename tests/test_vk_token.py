from __future__ import annotations

import unittest

from muza.vk_token import VkToken, VkTokenError, parse, parse_safe

REDIRECT = (
    "https://oauth.vk.ru/blank.html#access_token=vk1.a.ABC-123_xyz"
    "&expires_in=86400&user_id=331822730&email=test@example.com"
)


class ParseTests(unittest.TestCase):
    def test_full_redirect_url(self):
        token = parse(REDIRECT)
        self.assertEqual(token.value, "vk1.a.ABC-123_xyz")
        self.assertEqual(token.user_id, "331822730")
        self.assertEqual(token.expires_in, 86400)
        self.assertEqual(token.lifetime, "24 ч")

    def test_bare_token(self):
        self.assertEqual(parse("  vk1.a.ABC  ").value, "vk1.a.ABC")

    def test_quoted_token(self):
        self.assertEqual(parse('"vk1.a.ABC"').value, "vk1.a.ABC")

    def test_query_string_without_fragment(self):
        token = parse("https://oauth.vk.com/blank.html?access_token=vk1.a.Q&expires_in=0")
        self.assertEqual(token.value, "vk1.a.Q")
        self.assertEqual(token.expires_in, 0)

    def test_env_line(self):
        token = parse("VK_TOKEN=vk1.a.ENV")
        self.assertEqual(token.value, "vk1.a.ENV")

    def test_offline_token_has_no_expiry(self):
        token = parse("https://oauth.vk.com/blank.html#access_token=vk1.a.X")
        self.assertIsNone(token.expires_in)
        self.assertEqual(token.lifetime, "без срока (offline)")

    def test_empty(self):
        self.assertEqual(parse(""), VkToken(""))
        self.assertEqual(parse(None), VkToken(""))
        self.assertEqual(parse("   ").value, "")

    def test_url_without_token_is_an_error(self):
        with self.assertRaises(VkTokenError):
            parse("https://oauth.vk.com/blank.html#error=access_denied")

    def test_parse_safe_never_raises(self):
        self.assertEqual(parse_safe("https://oauth.vk.com/blank.html").value, "")


if __name__ == "__main__":
    unittest.main()

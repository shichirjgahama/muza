from __future__ import annotations

import unittest
from pathlib import Path

from muza.core.models import Track

try:
    from muza.web.app import STATIC_DIR, _track_json, create_app
except ImportError:
    STATIC_DIR = None
    create_app = None


def _track() -> Track:
    return Track(
        provider="deezer",
        provider_id="42",
        title="Get Lucky",
        artists=["Daft Punk", "Pharrell Williams"],
        album="Random Access Memories",
        duration=248,
        stream_url="https://cdn.example/preview.mp3",
        ext="mp3",
    )


@unittest.skipIf(create_app is None, "не установлен fastapi")
class TrackJsonTests(unittest.TestCase):
    def test_computed_fields_are_present(self):
        payload = _track_json(_track())

        self.assertEqual(payload["artist"], "Daft Punk, Pharrell Williams")
        self.assertEqual(payload["duration_str"], "4:08")
        self.assertEqual(payload["key"], "deezer:42")
        self.assertEqual(payload["album"], "Random Access Memories")


@unittest.skipIf(create_app is None, "не установлен fastapi")
class RoutesTests(unittest.TestCase):
    def test_expected_routes_exist(self):
        app = create_app()
        paths = {route.path for route in app.routes}
        for expected in (
            "/",
            "/api/providers",
            "/api/settings",
            "/api/search",
            "/api/resolve",
            "/api/my-music",
            "/api/download",
            "/api/job/{job_id}",
            "/api/history",
            "/api/probe",
            "/api/token",
            "/api/yandex-token",
        ):
            self.assertIn(expected, paths)

    def test_static_dir_is_shipped(self):
        self.assertTrue((Path(STATIC_DIR) / "index.html").is_file())
        self.assertTrue((Path(STATIC_DIR) / "app.js").is_file())
        self.assertTrue((Path(STATIC_DIR) / "style.css").is_file())

    def test_default_page_size_is_150(self):
        html = (Path(STATIC_DIR) / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="linkLimit" type="number" value="150"', html)
        self.assertIn('id="loadAll"', html)
        self.assertIn('id="loadMore"', html)
        self.assertIn('id="stopLoad"', html)
        self.assertIn('id="yandexToken"', html)


if __name__ == "__main__":
    unittest.main()

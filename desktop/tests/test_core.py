import json, os, sys, tempfile, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import downloader, lyrics, profile, recommender, searchfix
from ui.theme import THEMES, style_for

T1 = {"id": 1, "title": "Song", "artist": "Band", "artist_id": 7, "cover": "", "duration": 100}


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self._p, self._b = profile.PROFILE, profile.BAK
        profile.PROFILE = self.tmp / "profile.json"; profile.BAK = self.tmp / "profile.bak.json"
    def tearDown(self): profile.PROFILE, profile.BAK = self._p, self._b

    def test_like_and_weights(self):
        p = profile.Profile()
        self.assertTrue(p.toggle_like(T1)); self.assertTrue(p.is_liked(T1)); self.assertAlmostEqual(p.d["artists"]["7"]["w"], 3.0)
        self.assertFalse(p.toggle_like(T1)); self.assertFalse(p.is_liked(T1))
        p.event(T1, "skip"); self.assertAlmostEqual(p.d["artists"]["7"]["w"], 1.97)
    def test_dislike_recorded(self):
        p = profile.Profile(); p.event(T1, "dislike"); self.assertIn(1, p.d["dislikes"])
    def test_save_and_reload(self):
        p = profile.Profile(); p.toggle_like(T1); self.assertTrue(profile.Profile().is_liked(T1))
    def test_corrupt_file_recovers_from_backup(self):
        p = profile.Profile(); p.toggle_like(T1); p.save(); p.save()
        profile.BAK.write_text(profile.PROFILE.read_text("utf-8"), "utf-8")
        profile.PROFILE.write_text("{ битый json", "utf-8")
        q = profile.Profile(); self.assertEqual(q.recovered, "backup"); self.assertTrue(q.is_liked(T1))
    def test_corrupt_without_backup_starts_empty(self):
        profile.PROFILE.write_text("не json", "utf-8"); q = profile.Profile()
        self.assertEqual(q.recovered, "empty"); self.assertEqual(q.d["likes"], [])
    def test_export_import(self):
        p = profile.Profile(); p.toggle_like(T1); out = self.tmp / "out.json"; p.export_to(out)
        profile.PROFILE.unlink(); q = profile.Profile(); self.assertTrue(q.import_from(out)); self.assertTrue(q.is_liked(T1))
        (self.tmp / "bad.json").write_text(json.dumps({"x": 1}), "utf-8"); self.assertFalse(q.import_from(self.tmp / "bad.json"))


class RecommenderTests(unittest.TestCase):
    def setUp(self):
        self.orig = recommender.api
        def tracks(aid, n=12): return [{"id": aid * 100 + i, "title": f"t{i}", "artist": {"id": aid, "name": f"A{aid}"},
                                        "album": {"cover_medium": ""}, "duration": 120, "preview": "x"} for i in range(n)]
        def fake(path, **kw):
            if path.endswith("/top"): return {"data": tracks(int(path.split("/")[2]))}
            if path.endswith("/related"): return {"data": [{"id": int(path.split("/")[2]) + 1}, {"id": int(path.split("/")[2]) + 2}]}
            if path.endswith("/radio"): return {"data": tracks(50)}
            if path == "/search/playlist": return {"data": [{"id": 9}]}
            if path.startswith("/playlist/"): return {"data": tracks(60)}
            return {"data": []}
        recommender.api = fake
        class P: pass
        self.p = P(); self.p.d = {"artists": {"1": {"name": "A1", "w": 5.0}, "2": {"name": "A2", "w": 1.0}}, "likes": [], "dislikes": [],
                                  "snooze": {}, "explore": 0.4}
        self.r = recommender.Recommender(self.p)
    def tearDown(self): recommender.api = self.orig

    def test_modes_return_tracks(self):
        for mode, arg in (("wave", None), ("familiar", None), ("shake", None), ("artist", 1), ("only", 1), ("tag", "jazz"),
                          ("radio", {"id": 1})):
            self.assertTrue(self.r.batch(mode, arg), mode)
    def test_only_artist(self):
        self.assertTrue(all(t["artist_id"] == 1 for t in self.r.batch("only", 1)))
    def test_dislike_and_snooze_filtered(self):
        self.p.d["dislikes"] = [100, 101]; self.p.d["snooze"] = {"102": time.time() + 3600}
        ids = {t["id"] for t in self.r.batch("only", 1, n=20)}
        self.assertFalse(ids & {100, 101, 102})
    def test_banned_artist_excluded(self):
        self.p.d["artists"]["1"]["w"] = -10.0
        self.assertFalse([t for t in self.r.batch("wave", n=20) if t["artist_id"] == 1])


class HelperTests(unittest.TestCase):
    def test_lrc(self):
        ls = lyrics.parse_lrc("[00:01.50] one\n[00:05.00]two\n[00:03.25][00:09.00] repeat\n")
        self.assertEqual(ls[0], (1500, "one")); self.assertEqual([t for t, _ in ls], [1500, 3250, 5000, 9000])
        times = [t for t, _ in ls]
        self.assertEqual(lyrics.current_index(times, 0), -1); self.assertEqual(lyrics.current_index(times, 5100), 2)
    def test_search_variants(self):
        self.assertIn("привет", searchfix.query_variants("ghbdtn")); self.assertIn("rjirf", searchfix.query_variants("кошка"))
        self.assertEqual(searchfix.clean("Song (feat. X)"), "Song")
    def test_parse_track_line(self):
        self.assertEqual(searchfix.parse_track_line("3. Muse — Hysteria  https://www.deezer.com/track/1"), ("Muse", "Hysteria"))
        self.assertEqual(searchfix.parse_track_line("Just a title"), (None, "Just a title"))
    def test_cache_helpers(self):
        old = downloader.TMP; downloader.TMP = Path(tempfile.mkdtemp())
        try:
            (downloader.TMP / "5.m4a").write_bytes(b"0" * (1024 * 1024 + 10))
            self.assertEqual(downloader._existing(downloader.TMP, {"id": 5}), str(downloader.TMP / "5.m4a"))
            self.assertGreater(downloader.cache_size(), 0); self.assertEqual(downloader.clear_cache(), 1); self.assertEqual(downloader.cache_size(), 0)
        finally: downloader.TMP = old
    def test_themes(self):
        for name in THEMES:
            css = style_for(name); self.assertNotIn("{{", css); self.assertGreater(len(css), 3000)
        self.assertIn("#f3f5f9", style_for("Светлая")); style_for("Полночь")


if __name__ == "__main__":
    unittest.main()

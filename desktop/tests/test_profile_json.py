from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import core.profile as profile_module


class ProfileJsonTests(unittest.TestCase):
    def test_path_in_downloads_is_saved_as_string(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile_path = Path(tmp) / "profile.json"
            with patch.object(profile_module, "PROFILE", profile_path):
                profile = profile_module.Profile()
                profile.d["downloads"].append({"file": Path(tmp) / "song.mp3"})
                profile.save()

            saved = json.loads(profile_path.read_text("utf-8"))
            self.assertEqual(saved["downloads"][0]["file"], str(Path(tmp) / "song.mp3"))


if __name__ == "__main__":
    unittest.main()

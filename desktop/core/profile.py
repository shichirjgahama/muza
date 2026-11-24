import json, os, shutil, time
from pathlib import Path
from config import PROFILE


DELTA = {"like": 3.0, "dislike": -4.0, "skip": -1.0, "late": -0.2, "finish": 1.0}
BAK = PROFILE.with_name("profile.bak.json")
KEYS = ("artists", "likes", "dislikes")


class Profile:
    def __init__(self):
        self.d = {"artists": {}, "likes": [], "dislikes": [], "ready": False}
        self.recovered = None
        loaded = self._load(PROFILE)
        if loaded is None and PROFILE.exists():
            try: PROFILE.replace(PROFILE.with_name(f"profile.corrupt-{int(time.time())}.json"))
            except OSError: pass
            loaded = self._load(BAK)
            self.recovered = "backup" if loaded is not None else "empty"
        if loaded: self.d.update(loaded)
        self.d.setdefault("playlists", {}); self.d.setdefault("downloads", []); self.d.setdefault("snooze", {})
    @staticmethod
    def _load(path):
        try:
            data = json.loads(path.read_text("utf-8"))
            return data if isinstance(data, dict) else None
        except Exception: return None
    def save(self):
        tmp = PROFILE.with_name("profile.tmp")
        tmp.write_text(json.dumps(self.d, ensure_ascii=False, default=str), "utf-8")
        try:
            if PROFILE.exists() and (not BAK.exists() or time.time() - BAK.stat().st_mtime > 3600):
                shutil.copy2(PROFILE, BAK)
        except OSError: pass
        os.replace(tmp, PROFILE)
    def export_to(self, path):
        self.save(); shutil.copy2(PROFILE, path)
    def import_from(self, path):

        data = self._load(Path(path))
        if not data or not all(k in data for k in KEYS): return False
        try: shutil.copy2(PROFILE, PROFILE.with_name("profile.before-import.json"))
        except OSError: pass
        self.d = {"artists": {}, "likes": [], "dislikes": [], "ready": True}; self.d.update(data)
        self.d.setdefault("playlists", {}); self.d.setdefault("downloads", []); self.d.setdefault("snooze", {})
        self.save(); return True
    def bump(self, aid, name, delta):
        a = self.d["artists"].setdefault(str(aid), {"name": name, "w": 0.0})
        a["w"] = max(-10.0, min(20.0, a["w"] + delta))
    def event(self, t, kind):
        for a in self.d["artists"].values(): a["w"] *= 0.99
        self.bump(t["artist_id"], t["artist"], DELTA[kind])
        if kind == "dislike" and t["id"] not in self.d["dislikes"]: self.d["dislikes"].append(t["id"])
        self.save()
    def is_liked(self, t): return any(x["id"] == t["id"] for x in self.d["likes"])
    def toggle_like(self, t):
        if self.is_liked(t):
            self.d["likes"] = [x for x in self.d["likes"] if x["id"] != t["id"]]; self.save(); return False
        self.d["likes"].append(t)
        if t["id"] in self.d["dislikes"]: self.d["dislikes"].remove(t["id"])
        self.event(t, "like"); return True

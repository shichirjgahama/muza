import math, random, time
from collections import deque
from core.utils import api, tr


class Recommender:
    def __init__(self, prof):
        self.p = prof; self.top_c = {}; self.rel_c = {}; self.recent = deque(maxlen=80)
    def top(self, aid):
        if aid not in self.top_c: self.top_c[aid] = [tr(t) for t in api(f"/artist/{aid}/top", limit=40).get("data", [])]
        return self.top_c[aid]
    def related(self, aid):
        if aid not in self.rel_c: self.rel_c[aid] = [a["id"] for a in api(f"/artist/{aid}/related", limit=20).get("data", [])]
        return self.rel_c[aid]
    def _filter(self, tracks):
        d = self.p.d; seen, out = set(), []; now = time.time(); sn = d.get("snooze", {})
        for t in tracks:
            w = d["artists"].get(str(t["artist_id"]), {"w": 0})["w"]
            if (t["id"] in seen or t["id"] in d["dislikes"] or t["id"] in self.recent or w < -3
                    or sn.get(str(t["id"]), 0) > now): continue
            seen.add(t["id"]); out.append(t)
        return out
    def batch(self, mode="wave", arg=None, n=6):
        d = self.p.d; arts = d["artists"]
        if mode == "only":
            pool = list(self.top(int(arg))); random.shuffle(pool); return self._filter(pool)[:n] or pool[:n]
        if mode == "radio":
            pool = [tr(t) for t in api(f"/track/{arg['id']}/radio", limit=40).get("data", [])]
            random.shuffle(pool); return self._filter(pool)[:n]
        if mode == "tag":
            pls = api("/search/playlist", q=arg).get("data", [])[:3]; pool = []
            if pls:
                pid = random.choice(pls)["id"]
                pool = [tr(t) for t in api(f"/playlist/{pid}/tracks", limit=60).get("data", [])]
            pool.sort(key=lambda t: -(arts.get(str(t["artist_id"]), {"w": 0})["w"] + random.random() * 3))
            return self._filter(pool)[:n]
        good = [k for k, v in arts.items() if v["w"] > 0] or list(arts)
        wch = lambda keys: random.choices(keys, [math.exp(arts[k]["w"] / 4) for k in keys])[0]
        out, tries = [], 0
        while len(out) < n and tries < n * 4:
            tries += 1; r = random.random()
            if mode == "artist":
                a = int(arg); aid = a if r < .6 else random.choice(self.related(a) or [a])
            elif mode == "familiar":
                if d["likes"] and r < .4: out.append(random.choice(d["likes"])); continue
                aid = int(wch(good))
            elif mode == "shake":
                seed = int(random.choice(list(arts))); rel = self.related(seed)
                aid = random.choice(rel) if rel else seed
                rel2 = self.related(aid)
                if rel2 and random.random() < .5: aid = random.choice(rel2)
                if str(aid) in arts and random.random() < .8: continue
            else:
                seed = int(wch(good))
                aid = seed if r < 1 - d.get("explore", 0.4) else random.choice(self.related(seed) or [seed])
            if arts.get(str(aid), {"w": 0})["w"] < -3: continue
            pool = self.top(aid)
            if pool: out.append(random.choice(pool[:20]))
        return self._filter(out)

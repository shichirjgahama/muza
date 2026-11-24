import bisect, re
from config import HTTP, PROXIES

_STAMP = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


def parse_lrc(text):

    out = []
    for line in (text or "").splitlines():
        body = _STAMP.sub("", line).strip()
        for mm, ss in _STAMP.findall(line):
            out.append((int((int(mm) * 60 + float(ss)) * 1000), body))
    out.sort(key=lambda x: x[0])
    return out


def current_index(times, pos_ms):

    return bisect.bisect_right(times, pos_ms) - 1


def fetch_lyrics(artist, title):
    r = HTTP.get("https://lrclib.net/api/get", timeout=10, proxies=PROXIES,
                 params={"artist_name": artist, "track_name": title})
    if r.status_code != 200: return {"plain": "", "synced": []}
    j = r.json()
    return {"plain": j.get("plainLyrics") or "", "synced": parse_lrc(j.get("syncedLyrics") or "")}

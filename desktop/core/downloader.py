import sys, threading, time
from pathlib import Path
from config import PREF, PROXY, TMP, yt_dlp
from core.utils import api

try:
    from muza.desktop import bridge as _bridge
except ImportError:
    _bridge = None


URL_CACHE = {}
PRELOADING = {}
AUDIO_EXTS = ("m4a", "webm", "mp4", "opus", "mp3")
PRELOAD_LOCK = threading.Lock()
_TL = {}
_CK = {"bad": False}
_BROWSER_CACHE = "unset"


def _track_lock(key): return _TL.setdefault(key, threading.Lock())


def _find_available_browser():

    global _BROWSER_CACHE
    if _BROWSER_CACHE != "unset": return _BROWSER_CACHE
    _BROWSER_CACHE = None
    if sys.platform != "win32": return None
    home = Path.home(); L = home / "AppData/Local"; R = home / "AppData/Roaming"
    def pair(base): return [base / "Network/Cookies", base / "Cookies"]
    cands = [
        (("chrome",), pair(L / "Google/Chrome/User Data/Default")),
        (("edge",), pair(L / "Microsoft/Edge/User Data/Default")),
        (("firefox",), [R / "Mozilla/Firefox/Profiles"]),
        (("brave",), pair(L / "BraveSoftware/Brave-Browser/User Data/Default")),
        (("opera",), pair(R / "Opera Software/Opera Stable")),
        (("opera", str(R / "Opera Software/Opera GX Stable")), pair(R / "Opera Software/Opera GX Stable")),
        (("chrome", str(L / "Yandex/YandexBrowser/User Data/Default")), pair(L / "Yandex/YandexBrowser/User Data/Default")),
        (("vivaldi",), pair(L / "Vivaldi/User Data/Default")),
    ]
    for spec, paths in cands:
        if any(p.exists() for p in paths):
            _BROWSER_CACHE = spec; print(f"Найден браузер с куки: {spec[0]}"); return spec
    print("Браузер с куки не найден")
    return None


def yt_opts(cookies=True):
    o = {
        "format": "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best",
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "proxy": PROXY, "socket_timeout": 15,
        "extractor_args": {"youtube": {"player_client": ["tv", "web_creator", "ios", "android", "web"],
                                       "player_skip": ["webpage", "configs"]}},
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "referer": "https://www.youtube.com/",
    }
    if PREF.get("insecure"): o["no_check_certificate"] = True
    if cookies and PREF.get("cookies", True) and not _CK["bad"]:
        b = _find_available_browser()
        if b: o["cookiesfrombrowser"] = b
    return o


def cached_full(t):
    c = URL_CACHE.get(t["id"])
    if c and time.time() - c[1] < 4 * 3600 and Path(c[0]).exists(): return c[0]
    return None


def _existing(outdir, t):
    for ext in AUDIO_EXTS:
        f = outdir / f"{t['id']}.{ext}"
        if f.exists() and f.stat().st_size > 1024 * 1024: return str(f)
    return None


def fetch_audio(t, outdir, tok=None, box=None, lock=None, progress=None):

    out_str = str(outdir / f"{t['id']}.%(ext)s"); path = None
    last = [-10]
    def hook(d):
        if d.get("status") == "downloading":
            if box is not None and tok is not None and box[0] != tok: raise RuntimeError("cancelled")
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if progress and total:
                pct = min(100, int(100 * d.get("downloaded_bytes", 0) / total))
                if pct - last[0] >= 3 or pct >= 100: last[0] = pct; progress(pct)
    def attempt(cookies):
        opts = {**yt_opts(cookies), "outtmpl": out_str, "progress_hooks": [hook]}
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(f"ytsearch1:{t['artist']} {t['title']}", download=True)
            return y.prepare_filename(info["entries"][0] if info.get("entries") else info)
    def run():
        nonlocal path
        with _track_lock(f"{outdir}:{t['id']}"):
            path = _existing(outdir, t)
            if path: return
            use = "cookiesfrombrowser" in yt_opts(True)
            for cookies in ([True, False] if use else [False]):
                try:
                    path = attempt(cookies); return
                except Exception as e:
                    msg = str(e)
                    if "cancelled" in msg: return
                    print(f"yt-dlp error (cookies={cookies}): {msg[:300]}")
                    if cookies and any(w in msg.lower() for w in ("cookie", "dpapi", "decrypt", "database")):
                        _CK["bad"] = True
    if lock:
        with lock: run()
    else: run()
    if not path or not Path(path).exists(): path = _existing(outdir, t)
    if not path: raise RuntimeError(f"Не удалось получить файл для {t['title']}")
    return path


def full_url(t, tok=None, box=None, lock=None, progress=None):

    if _bridge is not None and _bridge.has(t):
        return _bridge.play_url(t, TMP)
    p = cached_full(t)
    if p: return Path(p).as_uri()
    if not yt_dlp: raise RuntimeError("yt-dlp не установлен — источник YouTube недоступен")
    path = fetch_audio(t, TMP, tok, box, lock, progress)
    URL_CACHE[t["id"]] = (path, time.time())
    return Path(path).as_uri()


def preview_url(t):
    try: return api(f"/track/{t['id']}").get("preview") or ""
    except Exception: return ""


def preload_full(t):
    if not yt_dlp or t["id"] in PRELOADING or cached_full(t): return
    ev = threading.Event(); PRELOADING[t["id"]] = (ev, None)
    def work():
        try: PRELOADING[t["id"]] = (ev, full_url(t, lock=PRELOAD_LOCK))
        except Exception as e: print("preload error:", e)
        finally: ev.set()
    threading.Thread(target=work, daemon=True).start()


def cache_size():
    try: return sum(f.stat().st_size for f in TMP.glob("*") if f.is_file())
    except OSError: return 0


def clear_cache():

    n = 0
    for f in TMP.glob("*"):
        try:
            if f.is_file(): f.unlink(); n += 1
        except OSError: pass
    URL_CACHE.clear(); PRELOADING.clear()
    return n


def clean_tmp(max_age=24 * 3600, max_bytes=1_500_000_000):

    try: files = sorted(TMP.glob("*"), key=lambda f: f.stat().st_mtime)
    except OSError: return
    total = sum(f.stat().st_size for f in files if f.is_file()); now = time.time()
    for f in files:
        try:
            if f.is_file() and (now - f.stat().st_mtime > max_age or total > max_bytes):
                total -= f.stat().st_size; f.unlink()
        except OSError: pass

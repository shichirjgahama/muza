import io, threading
from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QPixmap
from config import API, HTTP, PROXIES

try:
    from muza.desktop.bridge import api as _muza_api, register_raw as _register_raw
except ImportError:
    _muza_api = None
    _register_raw = None


class _StderrFilter(io.TextIOBase):
    NOISE = ("[av1_mf", "[h264_mf", "[hevc_mf", "[vp9_", "[vp8_", "[tls @", "[https @", "[hls @", "[swscaler @")
    def __init__(self, real): self.real = real; self._buf = ""
    def write(self, s):
        self._buf += s
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            if not line.startswith(self.NOISE): self.real.write(line + "\n")
        return len(s)
    def flush(self): self.real.flush()


def api(path, **params):
    if _muza_api is not None:
        return _muza_api(path, **params)
    return HTTP.get(API + path, params=params, timeout=10, proxies=PROXIES).json()


class Dispatcher(QObject):
    sig = Signal(object, object)
    def __init__(self):
        super().__init__(); self.sig.connect(self._run)
    @Slot(object, object)
    def _run(self, cb, res):
        try: cb(res)
        except RuntimeError: pass


D = None


def bg(fn, cb):
    def job():
        try: r = fn()
        except Exception as e:
            print("bg error:", e); r = None
        D.sig.emit(cb, r)
    threading.Thread(target=job, daemon=True).start()


def post(cb, arg):

    D.sig.emit(cb, arg)


def init_dispatcher():
    global D
    D = Dispatcher()


_cache = {}


def load_pix(url, cb):
    if url in _cache: cb(_cache[url]); return
    def done(b):
        if not b: return
        p = QPixmap(); p.loadFromData(b); _cache[url] = p; cb(p)
    bg(lambda: HTTP.get(url, timeout=10, proxies=PROXIES).content, done)


def tr(t):

    if isinstance(t.get("artist"), str) and "cover" in t:
        return t

    if _register_raw is not None and t.get("id") is not None:
        return _register_raw(t)
    return {"id": t["id"], "title": t["title"], "artist": t["artist"]["name"], "artist_id": t["artist"]["id"],
            "cover": (t.get("album") or {}).get("cover_medium", ""), "duration": t.get("duration", 0)}

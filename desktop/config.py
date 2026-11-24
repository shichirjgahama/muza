import colorsys, json, os, requests, subprocess, sys, tempfile
from pathlib import Path


if getattr(sys, "frozen", False):
    _base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    if (_base / "libvlc.dll").exists():
        os.environ.setdefault("PYTHON_VLC_LIB_PATH", str(_base / "libvlc.dll"))
        os.environ.setdefault("VLC_PLUGIN_PATH", str(_base / "plugins"))

try:
    import yt_dlp
except ImportError:
    yt_dlp = None
try:
    import vlc
except Exception:
    vlc = None


if sys.platform == "win32" and getattr(sys, "frozen", False):
    _OriginalPopen = subprocess.Popen
    class _Popen(_OriginalPopen):
        def __init__(self, *args, **kwargs):
            kwargs.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
            super().__init__(*args, **kwargs)
    subprocess.Popen = _Popen

DATA = Path.home() / ".pymusic_wave"
DATA.mkdir(exist_ok=True)
PROFILE = DATA / "profile.json"
DL = DATA / "downloads"
DL.mkdir(exist_ok=True)
TMP = Path(tempfile.gettempdir()) / "pymusic_cache"
TMP.mkdir(exist_ok=True)
MIME = "application/x-pymusic-track"
API = "https://api.deezer.com"
PROXY = os.environ.get("PYMUSIC_PROXY")
PROXIES = {"http": PROXY, "https": PROXY} if PROXY else None
HTTP = requests.Session()
SEEN = set()
PREF = {}


ACCENTS = {"Голубой": "#3EA6FF", "Фиолетовый": "#8B7BFF", "Розовый": "#FF5C93", "Зелёный": "#2ED47A", "Оранжевый": "#FF9A3D"}

def _saved(key, default):
    try: return json.loads(PROFILE.read_text("utf-8")).get(key, default)
    except Exception: return default

def _shade(hex_, dl=0.0):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b); l = max(0.0, min(1.0, l + dl))
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))

ACCENT = ACCENTS.get(_saved("accent", "Голубой"), "#3EA6FF")
ACCENT_HI = _shade(ACCENT, +0.12)
ACCENT_LO = _shade(ACCENT, -0.10)
ACCENT_DK = _shade(ACCENT, -0.28)
ACCENT_RGB = ",".join(str(int(ACCENT[i:i + 2], 16)) for i in (1, 3, 5))

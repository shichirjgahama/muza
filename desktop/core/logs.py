import logging, sys
from logging.handlers import RotatingFileHandler
from config import DATA

LOG = DATA / "pymusic.log"


class _Tee:

    def __init__(self, real, level): self.real, self.level, self.buf = real, level, ""
    def write(self, s):
        if self.real:
            try: self.real.write(s)
            except Exception: pass
        self.buf += s
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            if line.strip(): logging.getLogger("app").log(self.level, line)
        return len(s)
    def flush(self):
        if self.real:
            try: self.real.flush()
            except Exception: pass
    def isatty(self): return False


def setup_logging():
    h = RotatingFileHandler(LOG, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    root = logging.getLogger(); root.setLevel(logging.INFO); root.addHandler(h)
    sys.stdout = _Tee(sys.stdout, logging.INFO); sys.stderr = _Tee(sys.stderr, logging.WARNING)


def log_tail(n=40):
    try: return "\n".join(LOG.read_text("utf-8", errors="replace").splitlines()[-n:])
    except OSError: return ""

import logging, platform, sys, threading, traceback
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout
from config import DATA, vlc, yt_dlp
from core.logs import log_tail
from core.utils import post

_state = {"dlg": None, "count": 0}


def build_report(tb_text):
    try:
        import PySide6; qt = PySide6.__version__
    except Exception: qt = "?"
    try: ytv = yt_dlp.version.__version__ if yt_dlp else "нет"
    except Exception: ytv = "есть"
    return "\n".join(["PyMusic Wave — отчёт об ошибке", f"Python {sys.version.split()[0]} · {platform.platform()}",
                      f"PySide6 {qt} · VLC: {'есть' if vlc else 'нет'} · yt-dlp: {ytv}", "", tb_text,
                      "--- последние строки журнала ---", log_tail(40)])


class CrashDialog(QDialog):
    def __init__(self, tb_text):
        super().__init__(); self.setWindowTitle("Что-то пошло не так"); self.resize(680, 480); self.report = build_report(tb_text)
        v = QVBoxLayout(self); h = QLabel("Что-то пошло не так"); h.setObjectName("h1"); v.addWidget(h)
        m = QLabel("Приложение продолжит работу, но лучше перезапустить его. Скопируйте отчёт и пришлите разработчику.")
        m.setWordWrap(True); v.addWidget(m)
        box = QPlainTextEdit(self.report); box.setReadOnly(True); v.addWidget(box, 1)
        row = QHBoxLayout(); v.addLayout(row)
        cp = QPushButton("Скопировать отчёт"); cp.setObjectName("accent"); cp.clicked.connect(self.copy); row.addWidget(cp)
        lg = QPushButton("Папка с журналом"); lg.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA)))); row.addWidget(lg)
        row.addStretch(); cl = QPushButton("Закрыть"); cl.clicked.connect(self.close); row.addWidget(cl)
    def copy(self): QApplication.clipboard().setText(self.report)


def install_crash_handler():
    def show(text):
        d = _state["dlg"]
        if (d is not None and d.isVisible()) or _state["count"] >= 3: return
        _state["count"] += 1; _state["dlg"] = CrashDialog(text); _state["dlg"].show()
    def hook(et, ev, tb):
        if issubclass(et, KeyboardInterrupt): return sys.__excepthook__(et, ev, tb)
        text = "".join(traceback.format_exception(et, ev, tb)); logging.getLogger("crash").error(text)
        try: post(show, text)
        except Exception: pass
    sys.excepthook = hook
    threading.excepthook = lambda a: hook(a.exc_type, a.exc_value, a.exc_traceback)

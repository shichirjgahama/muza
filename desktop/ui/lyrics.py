from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QDialog, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit, QStackedWidget, QVBoxLayout
from config import ACCENT
from core.lyrics import current_index, fetch_lyrics
from core.utils import bg

DIM = "#6b7388"


class LyricsDialog(QDialog):
    def __init__(self, main):
        super().__init__(main); self.main = main; self.setWindowTitle("Текст песни"); self.resize(480, 640)
        self.track, self.times, self.cur, self.gen = None, [], -1, 0
        v = QVBoxLayout(self)
        self.title = QLabel(); self.title.setStyleSheet("font-weight:bold;font-size:16px"); v.addWidget(self.title)
        self.stack = QStackedWidget(); v.addWidget(self.stack, 1)
        self.info = QLabel(); self.info.setAlignment(Qt.AlignCenter); self.info.setWordWrap(True); self.stack.addWidget(self.info)
        self.lines = QListWidget(); self.lines.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lines.setStyleSheet("QListWidget::item { padding:8px; } QListWidget::item:hover { background:transparent; }")
        self.lines.itemClicked.connect(self._seek); self.stack.addWidget(self.lines)
        self.plain = QPlainTextEdit(); self.plain.setReadOnly(True); self.stack.addWidget(self.plain)
        self.timer = QTimer(self); self.timer.setInterval(150); self.timer.timeout.connect(self._tick); self.timer.start()
        self.follow(main.cur)
    def follow(self, t):

        self.track = t; self.gen += 1; g = self.gen; self.times = []; self.cur = -1
        self.stack.setCurrentIndex(0)
        if not t: self.title.setText("Ничего не играет"); self.info.setText(""); return
        self.title.setText(f"{t['artist']} — {t['title']}"); self.info.setText("Загрузка текста...")
        bg(lambda: fetch_lyrics(t["artist"], t["title"]), lambda r: g == self.gen and self._show(r))
    def _show(self, r):
        if r is None: self.info.setText("Не удалось загрузить текст (проверьте сеть/VPN)"); return
        if r["synced"]:
            self.lines.clear(); self.times = [ms for ms, _ in r["synced"]]
            for _, text in r["synced"]:
                it = QListWidgetItem(text or "♪"); it.setTextAlignment(Qt.AlignCenter)
                f = QFont(); f.setPixelSize(17); it.setFont(f); it.setForeground(QColor(DIM)); self.lines.addItem(it)
            self.stack.setCurrentIndex(1)
        elif r["plain"]:
            self.plain.setPlainText(r["plain"]); self.stack.setCurrentIndex(2)
        else:
            self.info.setText("Текст не найден"); self.stack.setCurrentIndex(0)
    def _tick(self):
        if not self.isVisible(): return
        if self.main.cur is not self.track: self.follow(self.main.cur); return
        if not self.times: return
        i = current_index(self.times, self.main.player.position())
        if i == self.cur: return
        if 0 <= self.cur < self.lines.count():
            old = self.lines.item(self.cur); old.setForeground(QColor(DIM)); fo = old.font(); fo.setBold(False); old.setFont(fo)
        self.cur = i
        if i >= 0:
            it = self.lines.item(i); it.setForeground(QColor(ACCENT)); fn = it.font(); fn.setBold(True); it.setFont(fn)
            self.lines.scrollToItem(it, QListWidget.ScrollHint.PositionAtCenter)
    def _seek(self, it):
        if self.times: self.main.player.setPosition(self.times[self.lines.row(it)])

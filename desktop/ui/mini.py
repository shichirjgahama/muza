from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from core.utils import load_pix
from ui.icons import rounded
from ui.widgets import FadeCover, IconBtn


class MiniPlayer(QWidget):
    def __init__(self, main):
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.main = main; self.setObjectName("mini"); self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedSize(380, 84); self._drag = None
        hl = QHBoxLayout(self); hl.setContentsMargins(12, 10, 10, 10)
        self.cover = FadeCover(); hl.addWidget(self.cover)
        col = QVBoxLayout(); col.setSpacing(0); col.addStretch()
        self.ttl = QLabel("-"); self.ttl.setStyleSheet("font-weight:bold"); self.art = QLabel(""); self.art.setStyleSheet("color:#9aa0a6")
        col.addWidget(self.ttl); col.addWidget(self.art); col.addStretch(); hl.addLayout(col, 1)
        self.prev = IconBtn("prev"); self.prev.clicked.connect(lambda: main.prev())
        self.pp = IconBtn("play", 20, True); self.pp.clicked.connect(lambda: main.toggle_pause())
        self.next = IconBtn("next"); self.next.clicked.connect(lambda: main.next())
        back = IconBtn("mini"); back.setToolTip("Вернуть большое окно"); back.clicked.connect(lambda: main.toggle_mini())
        for b in (self.prev, self.pp, self.next, back): hl.addWidget(b)
    def _elide(self, lab, text, w=150): lab.setText(QFontMetrics(lab.font()).elidedText(text, Qt.ElideRight, w))
    def update_now(self, t):
        self._elide(self.ttl, t["title"]); self._elide(self.art, t["artist"])
        if t["cover"]: load_pix(t["cover"], lambda p: self.main.cur is t and self.cover.set_pixmap(rounded(p, 60, 10)))
        else: self.cover.clear()
    def set_playing(self, on): self.pp.set_icon("pause" if on else "play")
    def place(self):
        g = QApplication.primaryScreen().availableGeometry(); self.move(g.right() - self.width() - 24, g.bottom() - self.height() - 24)
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton: self.move(e.globalPosition().toPoint() - self._drag)
    def mouseReleaseEvent(self, e): self._drag = None

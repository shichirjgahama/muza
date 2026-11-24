from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

STEPS = [
    ("Моя волна", "Нажмите на большой круг на главной странице: волна подстраивается под ваш вкус. "
                  "Лайк, дизлайк, пропуск и дослушивание — всё учитывается."),
    ("Настроение и новизна", "Ниже — карточки настроений и жанров. Переключатель «Новизна» регулирует, сколько новой музыки вы услышите."),
    ("Правый клик по треку", "В меню: плейлист, очередь, радио по треку, страница артиста, скачивание для офлайна, «не сейчас». "
                             "Треки можно перетаскивать на плейлисты."),
    ("Очередь, история, новинки", "В левом меню — очередь, история прослушиваний, свежие релизы ваших артистов и итоги."),
    ("Плеер", "Кнопка с тремя точками: таймер сна, мини-плеер, «не сейчас». Текст песни подсвечивается строка за строкой."),
]


class Tour(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent); self.setWindowTitle("Добро пожаловать"); self.resize(520, 300); self.i = 0
        v = QVBoxLayout(self)
        self.h = QLabel(); self.h.setObjectName("h1"); v.addWidget(self.h)
        self.t = QLabel(); self.t.setWordWrap(True); self.t.setAlignment(Qt.AlignTop | Qt.AlignLeft); v.addWidget(self.t, 1)
        self.dots = QLabel(); self.dots.setStyleSheet("color:#8a93a8"); v.addWidget(self.dots)
        row = QHBoxLayout(); v.addLayout(row)
        skip = QPushButton("Пропустить"); skip.clicked.connect(self.accept); row.addWidget(skip); row.addStretch()
        self.back = QPushButton("Назад"); self.back.clicked.connect(lambda: self.go(-1)); row.addWidget(self.back)
        self.nxt = QPushButton(); self.nxt.setObjectName("accent"); self.nxt.clicked.connect(lambda: self.go(1)); row.addWidget(self.nxt)
        self.show_step()
    def go(self, d):
        self.i += d
        if self.i >= len(STEPS): self.accept(); return
        self.show_step()
    def show_step(self):
        self.i = max(0, self.i); t, s = STEPS[self.i]
        self.h.setText(t); self.t.setText(s); self.back.setEnabled(self.i > 0)
        self.dots.setText("●" * (self.i + 1) + "○" * (len(STEPS) - self.i - 1))
        self.nxt.setText("Начать" if self.i == len(STEPS) - 1 else "Далее")

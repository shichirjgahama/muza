from PySide6.QtCore import QSize, QTimer, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QSlider, QToolButton, QVBoxLayout, QWidget)
from config import vlc
from core.downloader import cache_size, clear_cache
from core.engines import EQ_FREQS, EQ_PRESETS
from core.utils import api, bg, load_pix
from ui.icons import circle
from ui.theme import THEMES
import re
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QLineEdit, QMessageBox, QPlainTextEdit, QScrollArea
from config import ACCENTS, DATA
from core.searchfix import parse_track_line
from core.utils import post, tr


class EqDialog(QDialog):
    def __init__(self, main):
        super().__init__(main); self.main = main; self.setWindowTitle("Эквалайзер"); self.resize(680, 480)
        d = main.prof.d; real = main.player.has_vlc; v = QVBoxLayout(self)
        h = QLabel("Эквалайзер"); h.setObjectName("h1"); v.addWidget(h)
        if not real:
            n = QLabel("Эквалайзер работает только в режиме VLC: установите VLC (64-бит) с videolan.org и пакет python-vlc, включите VLC в настройках и перезапустите приложение.")
            n.setWordWrap(True); n.setStyleSheet("color:#ffb86b"); v.addWidget(n)
        top = QHBoxLayout(); v.addLayout(top); top.addWidget(QLabel("Пресет:"))
        self.preset = QComboBox(); self.preset.addItems(list(EQ_PRESETS)); top.addWidget(self.preset); top.addStretch()
        rs = QPushButton("Сбросить"); rs.clicked.connect(lambda: self.apply_preset("Плоский")); top.addWidget(rs)
        row = QHBoxLayout(); v.addLayout(row, 1); self.sl, self.lb = [], []
        vals = list(d.get("eq", [0] * 10)) + [0] * 10
        for i, name in enumerate(["Усил."] + EQ_FREQS):
            col = QVBoxLayout(); val = QLabel("0"); val.setAlignment(Qt.AlignCenter)
            sl = QSlider(Qt.Vertical); sl.setRange(-12, 12); sl.setEnabled(real)
            sl.setValue(int(d.get("preamp", 0)) if i == 0 else int(vals[i - 1]))
            fr = QLabel(name); fr.setAlignment(Qt.AlignCenter); fr.setStyleSheet("color:#9aa0a6;font-size:12px")
            col.addWidget(val); col.addWidget(sl, 1, Qt.AlignHCenter); col.addWidget(fr); row.addLayout(col)
            self.sl.append(sl); self.lb.append(val); sl.valueChanged.connect(self.changed)
        self.preset.activated.connect(lambda _: self.apply_preset(self.preset.currentText()))
        b = QPushButton("Готово"); b.setObjectName("accent"); b.clicked.connect(self.accept); v.addWidget(b)
        self.changed()
    def apply_preset(self, name):
        self.preset.setCurrentText(name)
        for sl, g in zip(self.sl[1:], EQ_PRESETS[name]): sl.blockSignals(True); sl.setValue(g); sl.blockSignals(False)
        self.changed()
    def changed(self, *_):
        for sl, l in zip(self.sl, self.lb): l.setText(f"{sl.value():+d}" if sl.value() else "0")
        pre, bands = self.sl[0].value(), [sl.value() for sl in self.sl[1:]]
        d = self.main.prof.d; d["eq"], d["preamp"] = bands, pre; self.main.prof.save()
        self.main.player.set_eq(bands, pre)


class SettingsDialog(QDialog):
    def __init__(self, main):
        super().__init__(main); self.main = main; self.setWindowTitle("Настройки"); self.resize(580, 680); d = main.prof.d
        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 12)
        sc = QScrollArea(); sc.setWidgetResizable(True); outer.addWidget(sc, 1)
        body = QWidget(); v = QVBoxLayout(body); sc.setWidget(body)
        def section(t): l = QLabel(t); l.setObjectName("section"); v.addWidget(l)
        def check(text, key, default=False, note=None):
            c = QCheckBox(text); c.setChecked(d.get(key, default)); c.toggled.connect(lambda x, k=key: main.set_pref(k, x)); v.addWidget(c); return c
        h = QLabel("Настройки"); h.setObjectName("h1"); v.addWidget(h)
        section("ОФОРМЛЕНИЕ")
        v.addWidget(QLabel("Тема")); th = QComboBox(); th.addItems(list(THEMES)); th.setCurrentText(d.get("theme", "Полночь"))
        th.currentTextChanged.connect(main.apply_theme); v.addWidget(th)
        v.addWidget(QLabel("Акцентный цвет (применится после перезапуска)")); ac = QComboBox(); ac.addItems(list(ACCENTS))
        ac.setCurrentText(d.get("accent", "Голубой")); ac.currentTextChanged.connect(lambda t: main.set_pref("accent", t)); v.addWidget(ac)
        section("ВОСПРОИЗВЕДЕНИЕ")
        eq = QPushButton("Эквалайзер..."); eq.clicked.connect(main.open_eq); v.addWidget(eq)
        check("Выравнивать громкость треков (VLC, после перезапуска)", "normalize")
        check("Использовать VLC как основной движок (после перезапуска)", "use_vlc", True).setEnabled(bool(vlc))
        pl = main.player
        st = QLabel("Сейчас играет: " + ("VLC" if pl.has_vlc else "Qt Multimedia (запасной)")
                    + ("" if pl.has_vlc or not pl.vlc_error else f" — VLC недоступен: {pl.vlc_error}"))
        st.setWordWrap(True); st.setStyleSheet("color:#9aa0a6"); v.addWidget(st)
        section("ЗАГРУЗКИ")
        check("Автоматически скачивать понравившиеся треки", "autodl")
        check("Использовать куки браузера для YouTube (если найден)", "cookies", True)
        check("Не проверять SSL-сертификаты (только если VPN ломает загрузку)", "insecure")
        crow = QHBoxLayout(); self.cache_l = QLabel(); crow.addWidget(self.cache_l, 1)
        cb = QPushButton("Очистить кэш треков"); cb.clicked.connect(self.clear); crow.addWidget(cb); v.addLayout(crow); self.upd_cache()
        section("ПРИЛОЖЕНИЕ")
        check("Сворачивать в трей при закрытии окна", "tray")
        prow = QHBoxLayout(); ex = QPushButton("Экспорт профиля..."); ex.clicked.connect(self.export_profile); prow.addWidget(ex)
        im = QPushButton("Импорт профиля..."); im.clicked.connect(self.import_profile); prow.addWidget(im); v.addLayout(prow)
        trow = QHBoxLayout(); tb = QPushButton("Показать подсказки заново"); tb.clicked.connect(main.show_tour); trow.addWidget(tb)
        lb = QPushButton("Папка с журналом"); lb.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA)))); trow.addWidget(lb)
        v.addLayout(trow); v.addStretch()
        b = QPushButton("Готово"); b.setObjectName("accent"); b.clicked.connect(self.accept); outer.addWidget(b)
    def upd_cache(self): self.cache_l.setText(f"Кэш треков: {cache_size() / 1048576:.0f} МБ")
    def clear(self):
        n = clear_cache(); self.upd_cache(); self.main.note(f"Кэш очищен (файлов удалено: {n})")
    def export_profile(self):
        p, _ = QFileDialog.getSaveFileName(self, "Экспорт профиля", str(Path.home() / "pymusic_profile.json"), "JSON (*.json)")
        if p: self.main.prof.export_to(p); self.main.note("Профиль сохранён в файл")
    def import_profile(self):
        p, _ = QFileDialog.getOpenFileName(self, "Импорт профиля", str(Path.home()), "JSON (*.json)")
        if not p: return
        yes = QMessageBox.StandardButton.Yes
        if QMessageBox.question(self, "Импорт профиля", "Текущий профиль будет заменён (копия сохранится). Продолжить?") != yes: return
        if self.main.prof.import_from(p): self.main.after_profile_import()
        else: self.main.note("Файл не похож на профиль PyMusic")


class ImportDialog(QDialog):

    def __init__(self, main):
        super().__init__(main); self.main = main; self.setWindowTitle("Импорт плейлиста"); self.resize(560, 540); self._name = "Импорт"
        v = QVBoxLayout(self); h = QLabel("Импорт плейлиста"); h.setObjectName("h1"); v.addWidget(h)
        m = QLabel("Вставьте список: по одному треку в строке, «Артист — Название». Нумерация и ссылки игнорируются.")
        m.setWordWrap(True); v.addWidget(m)
        self.name = QLineEdit(); self.name.setPlaceholderText("Название плейлиста"); v.addWidget(self.name)
        self.text = QPlainTextEdit(); v.addWidget(self.text, 1)
        self.st = QLabel(); self.st.setStyleSheet("color:#9aa0a6"); self.st.setWordWrap(True); v.addWidget(self.st)
        self.btn = QPushButton("Импортировать"); self.btn.setObjectName("accent"); self.btn.clicked.connect(self.run); v.addWidget(self.btn)
    def run(self):
        lines = [l for l in self.text.toPlainText().splitlines() if l.strip()]
        if not lines: self.st.setText("Список пуст"); return
        self._name = self.name.text().strip() or "Импорт"; self.btn.setEnabled(False)
        def work():
            found, missed = [], []
            for i, ln in enumerate(lines, 1):
                artist, title = parse_track_line(ln)
                try:
                    q = f'artist:"{artist}" track:"{title}"' if artist else title
                    res = api("/search", q=q, limit=1).get("data", [])
                    if not res and artist: res = api("/search", q=f"{artist} {title}", limit=1).get("data", [])
                    if res: found.append(tr(res[0]))
                    else: missed.append(ln.strip())
                except Exception: missed.append(ln.strip())
                post(self.on_prog, (i, len(lines)))
            return found, missed
        bg(work, self.done)
    def on_prog(self, a): self.st.setText(f"Ищу треки: {a[0]} из {a[1]}")
    def done(self, r):
        self.btn.setEnabled(True)
        if r is None: self.st.setText("Ошибка сети — попробуйте ещё раз"); return
        found, missed = r; pls = self.main.prof.d["playlists"]; n, k = self._name, 2
        while n in pls: n = f"{self._name} ({k})"; k += 1
        pls[n] = found; self.main.prof.save(); self.main.plpage.cur = n; self.main.refresh_bars()
        self.st.setText(f"Готово: плейлист «{n}», найдено {len(found)}, не найдено {len(missed)}"
                        + (" (ненайденные оставлены в поле выше)" if missed else ""))
        self.text.setPlainText("\n".join(missed)); self.main.nav(4)


class Onboarding(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent); self.setWindowTitle("PyMusic"); self.resize(780, 660)
        self.sel = {}; self.gen = 0
        v = QVBoxLayout(self)
        h = QLabel("Выберите любимых артистов"); h.setObjectName("h1"); v.addWidget(h)
        v.addWidget(QLabel("Минимум 3 — так Моя волна поймёт ваш вкус"))
        self.q = QLineEdit(); self.q.setPlaceholderText("Поиск артиста..."); v.addWidget(self.q)
        self.timer = QTimer(self, singleShot=True, interval=450)
        self.q.textChanged.connect(lambda: self.timer.start()); self.timer.timeout.connect(self.load)
        sc = QScrollArea(); sc.setWidgetResizable(True)
        self.holder = QWidget(); self.grid = QGridLayout(self.holder); sc.setWidget(self.holder); v.addWidget(sc)
        self.btn = QPushButton(); self.btn.setObjectName("accent"); self.btn.clicked.connect(self.accept); v.addWidget(self.btn)
        self.upd(); self.load()
    def upd(self):
        n = len(self.sel); self.btn.setEnabled(n >= 3)
        self.btn.setText(f"Продолжить ({n})" if n >= 3 else f"Выбрано {n} из 3")
    def load(self):
        self.gen += 1; g = self.gen; q = self.q.text().strip()
        def work():
            d = api("/search/artist", q=q, limit=30) if q else api("/chart/0/artists", limit=40)
            return d.get("data", [])
        bg(work, lambda arts: arts is not None and g == self.gen and self.fill(arts))
    def fill(self, arts):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w: w.deleteLater()
        for i, a in enumerate(arts):
            b = QToolButton(); b.setCheckable(True); b.setText(a["name"][:16])
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon); b.setIconSize(QSize(96, 96)); b.setFixedSize(124, 146)
            b.setChecked(a["id"] in self.sel); b.toggled.connect(lambda c, a=a: self.tog(a, c))
            load_pix(a["picture_medium"], lambda p, b=b: b.setIcon(QIcon(circle(p, 96))))
            self.grid.addWidget(b, i // 5, i % 5)
    def tog(self, a, c):
        if c: self.sel[a["id"]] = a["name"]
        else: self.sel.pop(a["id"], None)
        self.upd()

import random, sys, time
from PySide6.QtCore import QByteArray, QEasingCurve, QPropertyAnimation, QSize, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QFont, QFontDatabase, QIcon, QKeySequence, QShortcut
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QDialog, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMenu, QPlainTextEdit, QPushButton, QSlider, QStackedWidget, QToolButton, QVBoxLayout,
    QWidget)
from pathlib import Path
from config import ACCENT, DL, HTTP, PREF, PROXIES, vlc, yt_dlp
from core.downloader import (
    URL_CACHE, _CK, cached_full, clean_tmp, fetch_audio, full_url, preload_full, preview_url)
from core.engines import PlayerRouter
from core.profile import Profile
from core.recommender import Recommender
from core.utils import _StderrFilter, api, bg, init_dispatcher, load_pix, post, tr
from ui.dialogs import EqDialog, Onboarding, SettingsDialog
from ui.icons import circle, ico, rounded
from ui.pages import (ArtistPage, HistoryPage, PlaylistsPage, QueuePage, StatsPage, TastePage,
                      VKMyPage, VKPlaylistsPage, WavePage)
from ui.theme import STYLE, style_for
from ui.widgets import DropBar, FadeCover, IconBtn, Toast, TrackList, fmt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsDropShadowEffect
from ui.widgets import page_header
from PySide6.QtCore import QPoint, QTimer, QVariantAnimation
from PySide6.QtWidgets import QMenu, QSystemTrayIcon
from config import ACCENT
from core.logs import setup_logging
from core.searchfix import query_variants
from ui.crash import install_crash_handler

try:
    from muza.desktop import bridge as _bridge
except ImportError:
    _bridge = None
from ui.lyrics import LyricsDialog
from ui.mini import MiniPlayer
from ui.pages import NewReleasesPage
from ui.tour import Tour


class Main(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle("PyMusic Wave"); self.resize(1100, 720)
        self.prof = Profile(); self.rec = Recommender(self.prof); self.bars = []; self.dl_busy = set()
        PREF.update({k: self.prof.d[k] for k in ("cookies", "insecure", "use_vlc", "normalize") if k in self.prof.d})
        if self.prof.d.get("geo"): self.restoreGeometry(QByteArray.fromBase64(self.prof.d["geo"].encode()))
        self.player = PlayerRouter(); self.player.setVolume(self.prof.d.get("vol", 60) / 100)
        if self.player.has_vlc: self.player.set_eq(self.prof.d.get("eq", [0] * 10), self.prof.d.get("preamp", 0))
        self.queue, self.idx, self.cur = [], -1, None
        self.wave, self.wave_id, self.tok, self.loading, self.cur_full = None, 0, 0, False, False
        self.logged = None; self.seek_to = 0; self.cur_kind = "full"
        self._tok_box = [0]; self.fails = 0
        self.sleep_at, self.sleep_eot, self._fa, self._quitting, self.tray = None, False, None, False, None
        self.sleep_timer = QTimer(self); self.sleep_timer.timeout.connect(self._sleep_tick)

        root = QWidget(); self.setCentralWidget(root); self.toast = Toast(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        self.banner = self._vlc_banner(); outer.addWidget(self.banner)
        body = QHBoxLayout(); body.setSpacing(0); outer.addLayout(body, 1)
        side = QWidget(); side.setObjectName("side"); side.setFixedWidth(210); sv = QVBoxLayout(side)
        lw = QWidget(); lh = QHBoxLayout(lw); lh.setContentsMargins(6, 8, 0, 14)
        li = QLabel(); li.setPixmap(ico("wave", ACCENT, ACCENT, 30).pixmap(30, 30))
        logo = QLabel("PyMusic"); logo.setObjectName("logo")
        lh.addWidget(li); lh.addWidget(logo); lh.addStretch(); sv.addWidget(lw)
        grp = QButtonGroup(self)
        sv.setSpacing(2); sv.setContentsMargins(0, 8, 0, 10)
        for ic, name, page in [("#", "КАТАЛОГ", None), ("search", "Поиск", 1), ("sparkle", "Новинки", 10),
                               ("note", "Очередь", 8),
                               ("#", "МОЯ МЕДИА ТЕКА", None), ("wave", "Моя музыка VK", 11),
                               ("folder", "Плейлисты VK", 12), ("heart", "Любимое", 2),
                               ("folder", "Плейлисты", 4),
                               ("#", "ОФЛАЙН", None), ("download", "Скачанное", 6),
                               ("clock", "История", 9),
                               ("#", "ПРОФИЛЬ", None), ("chart", "Мой вкус", 3),
                               ("trophy", "Итоги", 5), ("wave", "Моя волна", 0)]:
            if ic == "#":
                sec = QLabel(name); sec.setObjectName("section"); sv.addWidget(sec); continue
            b = QPushButton("  " + name); b.setObjectName("nav"); b.setCheckable(True)
            b.setIcon(ico(ic)); b.setIconSize(QSize(22, 22))
            b.clicked.connect(lambda _, i=page: self.nav(i)); grp.addButton(b); sv.addWidget(b)
            if page == 1: b.setChecked(True)
        sv.addStretch()
        more = QPushButton("Изменить артистов"); more.clicked.connect(self.more_artists); sv.addWidget(more)
        stg = QPushButton("  Настройки"); stg.setIcon(ico("sliders")); stg.setIconSize(QSize(18, 18))
        stg.clicked.connect(self.open_settings); sv.addWidget(stg)
        body.addWidget(side)

        self.stack = QStackedWidget()
        cont = QWidget(); cl = QVBoxLayout(cont); cl.setContentsMargins(18, 14, 18, 0); cl.addWidget(self.stack)
        body.addWidget(cont, 1)
        self.wavepage = WavePage(self); self.stack.addWidget(self.wavepage)
        sp = QWidget(); sv2 = QVBoxLayout(sp)
        self.sq = QLineEdit(); self.sq.setPlaceholderText("Трек или исполнитель...")
        self.sq.returnPressed.connect(self.search); sv2.addWidget(self.sq)
        self.srcrow = QHBoxLayout(); self.srcrow.setAlignment(Qt.AlignLeft); sv2.addLayout(self.srcrow)
        sv2.addWidget(QLabel("Источники:"))
        self.source_checks = {}
        saved = self.prof.d.get("sources")
        saved = set(saved) if isinstance(saved, list) and saved else None
        try:
            from muza.desktop.bridge import sources as _sources

            for src in _sources():
                cb = QCheckBox(src["title"])
                cb.setEnabled(src["available"])
                cb.setChecked(
                    (saved is not None and src["name"] in saved)
                    or (saved is None and src["available"])
                )
                cb.setToolTip(src["reason"] or src["name"])
                self.srcrow.addWidget(cb)
                self.source_checks[src["name"]] = cb
            for cb in self.source_checks.values():
                cb.stateChanged.connect(self.save_sources)
        except ImportError:
            pass
        self.arow = QHBoxLayout(); self.arow.setAlignment(Qt.AlignLeft); sv2.addLayout(self.arow)
        self.bar_s = DropBar(self); sv2.addWidget(self.bar_s)
        self.slist = TrackList(self); self.slist.play.connect(self.play_list)
        sv2.addWidget(self.slist.wrap("search", "Найдите свою музыку", "Введите название трека или исполнителя и нажмите Enter."))
        self.stack.addWidget(sp)
        fp = QWidget(); fv = QVBoxLayout(fp); fv.addWidget(page_header("Любимое", "Треки, которые вы отметили сердечком"))
        self.bar_f = DropBar(self); fv.addWidget(self.bar_f)
        self.flist = TrackList(self); self.flist.play.connect(self.play_list)
        fv.addWidget(self.flist.wrap("heart", "Здесь будет ваше любимое", "Нажмите сердечко в плеере, чтобы сохранить трек."))
        self.stack.addWidget(fp)
        self.taste = TastePage(self); self.stack.addWidget(self.taste)
        self.plpage = PlaylistsPage(self); self.stack.addWidget(self.plpage)
        self.stats = StatsPage(self); self.stack.addWidget(self.stats)
        self.dlpage = QWidget(); dv = QVBoxLayout(self.dlpage)
        dh = QHBoxLayout(); dv.addLayout(dh)
        dh.addWidget(page_header("Скачанное", "Играют без интернета")); dh.addStretch()
        folder = QPushButton("Открыть папку"); folder.clicked.connect(self.open_downloads_folder)
        dh.addWidget(folder)
        self.bar_d = DropBar(self); dv.addWidget(self.bar_d)
        self.dlist = TrackList(self); self.dlist.mode = "downloads"; self.dlist.play.connect(self.play_list)
        dv.addWidget(self.dlist.wrap("download", "Пока ничего не скачано",
                                     "Правый клик по треку → «Скачать для офлайн». Скачанное играет без интернета."))
        self.stack.addWidget(self.dlpage)
        self.artpage = ArtistPage(self); self.stack.addWidget(self.artpage)
        self.queuepage = QueuePage(self); self.stack.addWidget(self.queuepage)
        self.histpage = HistoryPage(self); self.stack.addWidget(self.histpage)
        self.newpage = NewReleasesPage(self); self.stack.addWidget(self.newpage)
        self.vkmy = VKMyPage(self); self.stack.addWidget(self.vkmy)
        self.vkpl = VKPlaylistsPage(self); self.stack.addWidget(self.vkpl)
        self.stack.setCurrentIndex(1)

        bwrap = QWidget(); bwl = QVBoxLayout(bwrap); bwl.setContentsMargins(14, 4, 14, 14)
        bar = QWidget(); bar.setObjectName("bar"); bar.setAttribute(Qt.WA_StyledBackground, True); bar.setFixedHeight(88)
        sh = QGraphicsDropShadowEffect(bar); sh.setBlurRadius(36); sh.setOffset(0, 8); sh.setColor(QColor(0, 0, 0, 150))
        bar.setGraphicsEffect(sh); bwl.addWidget(bar); outer.addWidget(bwrap)
        bh = QHBoxLayout(bar); bh.setContentsMargins(18, 8, 18, 8)
        self.cover = FadeCover(); self.cover.customContextMenuRequested.connect(self.cover_menu); bh.addWidget(self.cover)
        info = QVBoxLayout(); self.ttl = QLabel("—"); self.art = QLabel("")
        self.ttl.setStyleSheet("font-weight:bold"); self.art.setStyleSheet("color:#9aa0a6")
        self.badge = QLabel(); self.badge.hide()
        trow = QHBoxLayout(); trow.setSpacing(8); trow.addWidget(self.ttl); trow.addWidget(self.badge); trow.addStretch()
        info.addLayout(trow); info.addWidget(self.art); bh.addLayout(info, 1)
        self.heart = IconBtn("heart"); self.heart.clicked.connect(lambda: self.cur and self.toggle_like(self.cur))
        self.dis = IconBtn("block"); self.dis.setToolTip("Не рекомендовать"); self.dis.clicked.connect(self.dislike)
        self.prev_b = IconBtn("prev"); self.prev_b.clicked.connect(self.prev)
        self.pp = IconBtn("play", 22, True); self.pp.clicked.connect(self.toggle_pause)
        self.next_b = IconBtn("next"); self.next_b.clicked.connect(lambda: self.next())
        self.lyr = IconBtn("lyrics"); self.lyr.setToolTip("Текст песни"); self.lyr.clicked.connect(self.show_lyrics)
        self.more_b = IconBtn("more"); self.more_b.setToolTip("Ещё: таймер сна, мини-плеер"); self.more_b.clicked.connect(self.more_menu)
        for b in (self.heart, self.dis, self.lyr, self.more_b, self.prev_b, self.pp, self.next_b): bh.addWidget(b)
        self.t1 = QLabel("0:00"); self.pos = QSlider(Qt.Horizontal); self.pos.setMinimumWidth(240)
        self.t2 = QLabel("0:00"); bh.addWidget(self.t1); bh.addWidget(self.pos, 2); bh.addWidget(self.t2)
        vi = QLabel(); vi.setPixmap(ico("volume", "#9aa0a6", "#9aa0a6", 20).pixmap(20, 20)); bh.addWidget(vi)
        self.vol = QSlider(Qt.Horizontal); self.vol.setRange(0, 100)
        self.vol.setValue(self.prof.d.get("vol", 60)); self.vol.setFixedWidth(100); bh.addWidget(self.vol)

        self.pos.sliderMoved.connect(self.player.setPosition)
        self.vol.valueChanged.connect(self.on_vol)
        self.player.positionChanged.connect(self.on_pos)
        self.player.durationChanged.connect(lambda d: (self.pos.setRange(0, d), self.t2.setText(fmt(d))))
        self.player.mediaStatusChanged.connect(self.on_status)
        self.player.playbackStateChanged.connect(self.on_state)
        self.player.errorOccurred.connect(self.on_err)
        for key, fn in (("Ctrl+Space", self.toggle_pause), ("Ctrl+Right", lambda: self.next()), ("Ctrl+Left", self.prev)):
            QShortcut(QKeySequence(key), self, activated=fn)
        for key, fn in ((Qt.Key_MediaTogglePlay if hasattr(Qt, "Key_MediaTogglePlay") else Qt.Key_MediaPlay, self.toggle_pause),
                        (Qt.Key_MediaNext, lambda: self.next()), (Qt.Key_MediaPrevious, self.prev)):
            QShortcut(QKeySequence(key), self, activated=fn)
        self.mini = MiniPlayer(self); self._setup_tray()

    def switch(self, i):
        self.stack.setCurrentIndex(i); w = self.stack.currentWidget()
        eff = QGraphicsOpacityEffect(w); w.setGraphicsEffect(eff)
        a = QPropertyAnimation(eff, b"opacity", w); a.setDuration(240); a.setStartValue(0.0); a.setEndValue(1.0)
        a.setEasingCurve(QEasingCurve.OutCubic); a.finished.connect(lambda w=w: w.setGraphicsEffect(None))
        a.start(); self._nav_anim = a
    def set_heart(self, liked): self.heart.set_icon("heart_fill" if liked else "heart", liked)
    def nav(self, i):
        self.switch(i); self.refresh_bars()
        if i == 0: self.wavepage.rebuild()
        if i == 2: self.flist.set_tracks(self.prof.d["likes"])
        if i == 3: self.taste.refresh()
        if i == 4: self.plpage.refresh()
        if i == 5: self.stats.refresh()
        if i == 6: self.dlist.set_tracks([x for x in self.prof.d["downloads"] if Path(x["file"]).exists()])
        if i == 8: self.queuepage.refresh()
        if i == 9: self.histpage.refresh()
        if i == 10: self.newpage.refresh()
        if i == 12: self.vkpl.refresh()
    def more_artists(self):
        dlg = Onboarding(self)
        if dlg.exec(): self.add_artists(dlg.sel); self.wavepage.rebuild()
    def add_artists(self, sel):
        for aid, name in sel.items(): self.prof.bump(aid, name, 5.0)
        self.prof.d["ready"] = True; self.prof.save()
    def save_sources(self, *_args):
        self.prof.d["sources"] = [
            name for name, cb in self.source_checks.items() if cb.isChecked()
        ]
        self.prof.save()

    def search(self):
        q = self.sq.text().strip()
        if not q: return
        sources = (
            [name for name, cb in self.source_checks.items() if cb.isChecked()]
            if getattr(self, "source_checks", None) else None
        )
        self.slist.skeleton()
        def work():
            for qq in query_variants(q):
                tracks = [tr(t) for t in api("/search", q=qq, providers=sources).get("data", [])[:30]]
                if tracks: return tracks, api("/search/artist", q=qq, limit=6).get("data", []), qq
            return [], [], q
        def done(r):
            if r is None or not r[0]:
                self.slist.set_tracks([]); self.slist.empty.set_text("Ничего не нашли", "Попробуйте другой запрос или проверьте сеть/VPN.")
                return
            tracks, arts, used = r
            if used != q: self.note(f"Показаны результаты для «{used}»")
            self.slist.set_tracks(tracks); self.show_artists(arts)
        bg(work, done)
    def show_artists(self, arts):
        while self.arow.count():
            w = self.arow.takeAt(0).widget()
            if w: w.deleteLater()
        for a in arts[:6]:
            b = QToolButton(); b.setText(a["name"][:12]); b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(64, 64)); b.setFixedSize(92, 100); b.setToolTip("Страница артиста")
            load_pix(a["picture_medium"], lambda p, b=b: b.setIcon(QIcon(circle(p, 64))))
            b.clicked.connect(lambda _, a=a: self.open_artist(a["id"])); self.arow.addWidget(b)

    def play_list(self, tracks, i):
        if self.cur: self.log_listen(self.cur, self.player.position())
        self.tok += 1; self._tok_box[0] = self.tok; self.player.stop()
        self.wave = None; self.wave_id += 1; self.queue = list(tracks); self.play_idx(i)
    def start_wave(self, mode="wave", arg=None, title="Моя волна"):
        if mode not in ("artist", "radio", "only") and not self.prof.d["artists"]:
            self.more_artists()
            if not self.prof.d["artists"]: return
        self.wave = (mode, arg); self.wave_id += 1; self.queue, self.idx = [], -1
        self.wavepage.sub.setText(f"Настройка: {title}"); self.loading = False
        if mode == "radio": self.queue = [arg]; self.play_idx(0)
        else: self.refill(True)
    def wave_toggle(self):
        if self.wave and self.cur: self.toggle_pause()
        else: self.start_wave()
    def refill(self, play_first=False):
        if self.loading or not self.wave: return
        self.loading = True; mode, arg = self.wave; wid = self.wave_id
        def work():
            for _ in range(3):
                b = self.rec.batch(mode, arg)
                if b: return b
            return []
        def done(b):
            self.loading = False
            if wid != self.wave_id: return
            if not b: self.wavepage.sub.setText("Не удалось получить треки. Проверьте сеть/VPN"); return
            start = len(self.queue); self.queue += b; self.queue_changed()
            if play_first: self.play_idx(start)
        bg(work, done)
    def play_idx(self, i):
        if not 0 <= i < len(self.queue): return
        self.log_listen(self.cur, self.player.position())
        self.idx = i; t = self.cur = self.queue[i]
        self.tok += 1; tok = self.tok; self._tok_box[0] = tok
        self.rec.recent.append(t["id"]); self.set_now(t)
        dl = self.dl_of(t); local = dl["file"] if dl else None
        def resolve():
            if local: return Path(local).as_uri(), "local"
            u = cached_full(t)
            if u: return Path(u).as_uri(), "full"
            try: return full_url(t, tok, self._tok_box, progress=lambda p: post(self.on_dl_progress, (tok, p))), "full"
            except Exception as e:
                if tok != self.tok: return None, "full"
                print("полный трек не получен, играю превью:", e)
                pu = preview_url(t)
                return (pu, "preview") if pu else (None, "full")
        def first(res):
            if tok != self.tok: return
            url, kind = res if res else (None, "full")
            if not url:
                self.fails += 1
                if self.fails >= 4:
                    self.note("Не удаётся загрузить треки — проверьте VPN/интернет"); self.set_badge("none"); return
                self.note("Трек недоступен, переключаю..."); self.next(auto=True); return
            self.cur_full = kind != "preview"; self.cur_kind = kind; self.set_badge(kind)
            self.player.play_url(QUrl(url), kind, start_vol=0.0); self._fade(0.0, self.player._vol, 500)
        self.set_badge("loading")
        bg(resolve, first)
        self.queue_changed()
        for off in (1, 2):
            if i + off < len(self.queue): preload_full(self.queue[i + off])
        if self.wave and len(self.queue) - i <= 3: self.refill()
    def next(self, auto=False):
        if self.cur:
            self.log_listen(self.cur, self.player.position())
            if not auto: self.feedback_skip()
        self.tok += 1; self._tok_box[0] = self.tok; self.player.stop()
        if self.idx + 1 < len(self.queue): self.play_idx(self.idx + 1)
        elif self.wave: self.refill(True)
    def prev(self):
        if self.player.position() > 3000: self.player.setPosition(0)
        elif self.idx > 0: self.player.stop(); self.play_idx(self.idx - 1)
        else: self.player.setPosition(0)
    def feedback_skip(self):
        d = self.player.duration()
        if d > 0: self.prof.event(self.cur, "skip" if self.player.position() / d < .5 else "late")

    def toggle_like(self, t):
        liked = self.prof.toggle_like(t)
        if self.cur and self.cur["id"] == t["id"]:
            self.set_heart(liked)
            if liked: self.heart.pop()
        self.note("Добавлено в любимое" if liked else "Убрано из любимого")
        if liked and self.prof.d.get("autodl"): self.download(t)
    def dislike(self):
        if not self.cur: return
        self.prof.event(self.cur, "dislike"); self.next(auto=True)
    def add_to_playlist(self, name, t):
        pl = self.prof.d["playlists"].setdefault(name, [])
        if any(x["id"] == t["id"] for x in pl): self.note(f"Уже в плейлисте «{name}»"); return
        pl.append(t); self.prof.save(); self.note(f"Добавлено в «{name}»")
    def remove_from_playlist(self, t):
        pg = self.plpage
        if pg.cur:
            self.prof.d["playlists"][pg.cur] = [x for x in self.prof.d["playlists"][pg.cur] if x["id"] != t["id"]]
            self.prof.save(); pg.refresh()
    def open_artist(self, aid): self.artpage.open(aid); self.switch(7)
    def log_listen(self, t, ms):
        if t is None or self.logged is t: return
        self.logged = t
        if ms >= 10000:
            h = self.prof.d.setdefault("history", [])
            h.append({"id": t["id"], "title": t["title"], "artist": t["artist"], "artist_id": t["artist_id"],
                      "cover": t["cover"], "ts": time.time(), "ms": int(ms)})
            del h[:-2000]; self.prof.save()

    def queue_changed(self):
        if self.stack.currentIndex() == 8: self.queuepage.refresh()
    def queue_next(self, t):
        if self.cur is None: self.play_list([t], 0); return
        self.queue.insert(self.idx + 1, t); self.note("Сыграет следующим"); self.queue_changed()
    def queue_add(self, t):
        if self.cur is None: self.play_list([t], 0); return
        self.queue.append(t); self.note("Добавлено в очередь"); self.queue_changed()
    def queue_remove(self, t):
        for j in range(self.idx + 1, len(self.queue)):
            if self.queue[j]["id"] == t["id"]: del self.queue[j]; break
        self.queue_changed()
    def queue_clear(self):
        del self.queue[self.idx + 1:]; self.note("Очередь очищена"); self.queue_changed()
        if self.wave: self.refill()
    def queue_shuffle(self):
        up = self.queue[self.idx + 1:]; random.shuffle(up); self.queue[self.idx + 1:] = up; self.queue_changed()

    def on_dl_progress(self, arg):
        tok, pct = arg
        if tok == self.tok and self.cur_kind != "local":
            self.badge.setText(f"ЗАГРУЗКА {pct}%"); self.badge.show()
    def _vlc_banner(self):
        w = QWidget(); w.setObjectName("banner"); w.setAttribute(Qt.WA_StyledBackground, True)
        hl = QHBoxLayout(w); hl.setContentsMargins(16, 8, 16, 8); pl = self.player
        why = pl.vlc_error or ("пакет python-vlc не найден (pip install python-vlc)" if not vlc
                               else "VLC не найден или не подходит по разрядности (нужен 64-бит)")
        msg = QLabel(f"VLC не подключён: эквалайзер недоступен, а некоторые форматы могут не играть. Причина: {why}")
        msg.setWordWrap(True); msg.setStyleSheet("color:#ffcf70"); hl.addWidget(msg, 1)
        dl = QPushButton("Скачать VLC"); hl.addWidget(dl)
        dl.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://www.videolan.org/vlc/")))
        hide = QPushButton("Скрыть"); hl.addWidget(hide)
        hide.clicked.connect(lambda: (w.hide(), self.set_pref("hide_vlc_hint", True)))
        w.setVisible((not pl.has_vlc) and self.prof.d.get("use_vlc", True) and not self.prof.d.get("hide_vlc_hint"))
        return w
    def note(self, text): self.toast.show_text(text)

    def more_menu(self):
        m = QMenu(self)
        sn = m.addAction("Не сейчас (скрыть трек на сутки)")
        sm = m.addMenu("Таймер сна")
        acts = {sm.addAction(f"{x} мин" if x < 60 else f"{x // 60} ч"): x for x in (15, 30, 45, 60, 120)}
        eot = sm.addAction("До конца трека"); off = sm.addAction("Выключить таймер") if (self.sleep_at or self.sleep_eot) else None
        mini = m.addAction("Мини-плеер"); eq = m.addAction("Эквалайзер...")
        a = m.exec(self.more_b.mapToGlobal(QPoint(0, -10 - m.sizeHint().height())))
        if a is None: return
        if a == sn and self.cur: self.snooze(self.cur)
        elif a in acts: self.set_sleep(minutes=acts[a])
        elif a == eot: self.set_sleep(eot=True)
        elif a == off: self.set_sleep()
        elif a == mini: self.toggle_mini()
        elif a == eq: self.open_eq()
    def set_sleep(self, minutes=None, eot=False):
        self.sleep_timer.stop(); self.sleep_at = None; self.sleep_eot = eot
        if minutes: self.sleep_at = time.time() + minutes * 60; self.sleep_timer.start(1000); self.note(f"Музыка остановится через {minutes} мин")
        elif eot: self.note("Музыка остановится после этого трека")
        else: self.note("Таймер сна выключен")
    def _sleep_tick(self):
        if self.sleep_at and time.time() >= self.sleep_at:
            self.sleep_timer.stop(); self.sleep_at = None; base = self.player._vol
            def stop():
                self.player.pause(); self.player.setVolume(base); self.note("Таймер сна: музыка остановлена")
            self._fade(base, 0.0, 6000, stop)
    def _fade(self, a, b, ms, then=None):
        if self._fa: self._fa.stop()
        an = QVariantAnimation(self); an.setDuration(ms); an.setStartValue(float(a)); an.setEndValue(float(b))
        an.valueChanged.connect(lambda v: self.player.eng().audio.setVolume(float(v)))
        if then: an.finished.connect(then)
        self._fa = an; an.start()

    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable(): return
        self.tray = QSystemTrayIcon(ico("wave", ACCENT, ACCENT, 32), self); self.tray.setToolTip("PyMusic Wave")
        self._tray_menu = QMenu()
        for text, fn in (("Играть / пауза", self.toggle_pause), ("Следующий", lambda: self.next()), ("Предыдущий", self.prev),
                         ("Мини-плеер", self.toggle_mini), ("Показать окно", self.show_normal), ("Выход", self.quit_app)):
            self._tray_menu.addAction(text).triggered.connect(lambda _=False, f=fn: f())
        self.tray.setContextMenu(self._tray_menu)
        self.tray.activated.connect(lambda r: self.show_normal() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.show()
    def show_normal(self):
        self.mini.hide(); self.showNormal(); self.raise_(); self.activateWindow()
    def toggle_mini(self):
        if self.mini.isVisible(): self.show_normal(); return
        if self.cur: self.mini.update_now(self.cur)
        self.mini.place(); self.mini.show(); self.hide()
    def quit_app(self): self._quitting = True; self.close()
    def show_tour(self): Tour(self).exec(); self.set_pref("tour_done", True)
    def after_start(self):
        if self.prof.recovered == "backup": self.note("Профиль был повреждён — восстановлен из резервной копии")
        elif self.prof.recovered == "empty": self.note("Профиль был повреждён и не восстановлен — начинаем заново")
        elif not self.prof.d.get("tour_done"): self.show_tour()
    def after_profile_import(self):
        self.wavepage.rebuild(); self.nav(0); self.note("Профиль загружен")
    def refresh_bars(self):
        for b in self.bars: b.refresh()
    def open_playlist(self, name): self.plpage.cur = name; self.nav(4)
    def open_settings(self): SettingsDialog(self).exec()
    def open_eq(self): EqDialog(self).exec()
    def set_pref(self, k, v):
        self.prof.d[k] = v; PREF[k] = v; self.prof.save()
        if k == "cookies": _CK["bad"] = False
    def apply_theme(self, name):
        self.prof.d["theme"] = name; QApplication.instance().setStyleSheet(style_for(name)); self.prof.save()
        for w in self.findChildren(QWidget): w.update()
    def set_badge(self, kind):
        map_ = {"local": ("ОФЛАЙН", "#1f7a4d", "#d8ffe9"), "full": ("ПОЛНЫЙ", ACCENT, "#06121c"),
                "loading": ("ПОИСК", "#3a3e47", "#e8eaed"), "preview": ("ПРЕВЬЮ 30 С", "#3a3e47", "#e8eaed")}
        if kind not in map_: self.badge.hide(); return
        txt, bgc, fg = map_[kind]; self.badge.setText(txt); self.badge.show()
        self.badge.setStyleSheet(f"background:{bgc};color:{fg};border-radius:8px;padding:1px 8px;font-size:10px;font-weight:bold")
    def cover_menu(self, pos):
        if self.cur: self.track_menu(self.cur, self.cover.mapToGlobal(pos))
    def share(self, t):
        QApplication.clipboard().setText(f"{t['artist']} — {t['title']}\nhttps://www.deezer.com/track/{t['id']}")
        self.note("Название и ссылка скопированы")
    def ban_artist(self, t):
        a = self.prof.d["artists"].setdefault(str(t["artist_id"]), {"name": t["artist"], "w": 0.0}); a["w"] = -10.0
        self.prof.save(); self.note(f"Больше не буду рекомендовать: {t['artist']}")
        if self.cur and self.cur["artist_id"] == t["artist_id"]: self.next(auto=True)
    def snooze(self, t):
        self.prof.d["snooze"][str(t["id"])] = time.time() + 86400; self.prof.save()
        self.note("Скрою этот трек на сутки")
        if self.cur and self.cur["id"] == t["id"]: self.next(auto=True)
    def dl_of(self, t):
        for x in self.prof.d["downloads"]:
            if x["id"] == t["id"] and Path(x["file"]).exists(): return x
        return None
    def download(self, t):
        if self.dl_of(t) or t["id"] in self.dl_busy: return
        self.dl_busy.add(t["id"]); self.note(f"Скачиваю: {t['title']}")
        if _bridge is not None and _bridge.has(t):
            work = lambda: _bridge.download_track(t, DL)
        else:
            if not yt_dlp:
                self.dl_busy.discard(t["id"])
                self.note("Для скачивания нужен yt-dlp"); return
            work = lambda: fetch_audio(t, DL)
        def done(path):
            self.dl_busy.discard(t["id"])
            if path and Path(path).exists():
                self.prof.d["downloads"].append({**t, "file": str(path)}); self.prof.save()
                self.note("Скачано: " + t["title"])
                if self.stack.currentIndex() == 6: self.nav(6)
            else: self.note("Не удалось скачать трек")
        bg(work, done)
    def open_downloads_folder(self):

        DL.mkdir(parents=True, exist_ok=True)
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(DL))):
            self.note("Не удалось открыть папку: " + str(DL))

    def remove_download(self, t):
        x = self.dl_of(t)
        if x:
            try: Path(x["file"]).unlink()
            except OSError: pass
        self.prof.d["downloads"] = [y for y in self.prof.d["downloads"] if y["id"] != t["id"]]; self.prof.save()
        self.note("Загрузка удалена")
        if self.stack.currentIndex() == 6: self.nav(6)
    def track_menu(self, t, gpos, mode=None):
        m = QMenu(self)
        fav = m.addAction("Убрать из любимого" if self.prof.is_liked(t) else "Добавить в любимое")
        pm = m.addMenu("Добавить в плейлист"); pacts = {pm.addAction(n): n for n in self.prof.d["playlists"]}
        if not pacts: pm.setEnabled(False)
        dl = self.dl_of(t); dla = m.addAction("Удалить загрузку" if dl else "Скачать для офлайн")
        rm = m.addAction("Убрать из плейлиста") if mode == "playlist" else None
        qrm = m.addAction("Убрать из очереди") if mode == "queue" else None
        m.addSeparator(); qn = m.addAction("Играть следующим"); qa = m.addAction("Добавить в очередь")
        m.addSeparator()
        radio = m.addAction("Радио по треку"); page = m.addAction("Страница артиста")
        only = m.addAction("Только этот артист"); notme = m.addAction("Без этого артиста")
        snooze = m.addAction("Не сейчас (скрыть на сутки)")
        m.addSeparator(); share = m.addAction("Поделиться"); copy = m.addAction("Копировать название")
        a = m.exec(gpos)
        if a is None: return
        if a == fav:
            self.toggle_like(t)
            if self.stack.currentIndex() == 2: self.nav(2)
        elif a in pacts: self.add_to_playlist(pacts[a], t)
        elif a == dla: self.remove_download(t) if dl else self.download(t)
        elif a == rm: self.remove_from_playlist(t)
        elif a == qrm: self.queue_remove(t)
        elif a == qn: self.queue_next(t)
        elif a == qa: self.queue_add(t)
        elif a == radio: self.start_wave("radio", t, f"Радио: {t['title']}")
        elif a == page: self.open_artist(t["artist_id"])
        elif a == only: self.start_wave("only", t["artist_id"], f"Только {t['artist']}")
        elif a == notme: self.ban_artist(t)
        elif a == snooze: self.snooze(t)
        elif a == share: self.share(t)
        elif a == copy: QApplication.clipboard().setText(f"{t['artist']} — {t['title']}"); self.note("Название скопировано")
    def on_vol(self, v):
        if self._fa: self._fa.stop()
        self.player.setVolume(v / 100); self.prof.d["vol"] = v; self.wavepage.viz.vol = v / 100
    def closeEvent(self, e):
        if self.prof.d.get("tray") and self.tray and not self._quitting:
            e.ignore(); self.hide(); self.tray.showMessage("PyMusic Wave", "Музыка продолжает играть в трее"); return
        self.log_listen(self.cur, self.player.position())
        self.prof.d["geo"] = bytes(self.saveGeometry().toBase64()).decode()
        self.prof.save(); self.mini.hide()
        if self.tray: self.tray.hide()
        super().closeEvent(e)
    def reset_profile(self):
        self.player.stop(); self.queue, self.idx, self.cur = [], -1, None
        self.wave = None; self.wave_id += 1; self.rec.recent.clear()
        self.prof.d.update({"artists": {}, "likes": [], "dislikes": [], "ready": False}); self.prof.save()
        self.more_artists(); self.nav(0)
    def show_lyrics(self):
        if getattr(self, "_lyr", None) is None: self._lyr = LyricsDialog(self)
        else: self._lyr.follow(self.cur)
        self._lyr.show(); self._lyr.raise_()
    def set_now(self, t):
        self.ttl.setText(t["title"]); self.art.setText(t["artist"])
        self.wavepage.now.setText(f"Сейчас: {t['artist']} — {t['title']}"); self.mini.update_now(t)
        self.set_heart(self.prof.is_liked(t))
        if not t["cover"]: self.cover.clear()
        else: load_pix(t["cover"], lambda p: self.cur is t and self.cover.set_pixmap(rounded(p, 60, 10)))
    def toggle_pause(self):
        if self.player.playbackState() == QMediaPlayer.PlayingState: self.player.pause()
        else: self.player.play()
    def on_pos(self, p):
        if p > 1500: self.fails = 0
        if not self.pos.isSliderDown(): self.pos.setValue(p)
        self.t1.setText(fmt(p))
    def on_state(self, s):
        pl = s == QMediaPlayer.PlayingState
        self.pp.set_icon("pause" if pl else "play"); self.wavepage.big.set_playing(pl); self.wavepage.viz.set_playing(pl); self.mini.set_playing(pl)
    def on_status(self, s):
        if self.seek_to and s in (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia):
            self.player.setPosition(self.seek_to); self.seek_to = 0
        if s == QMediaPlayer.MediaStatus.EndOfMedia and self.cur:
            self.log_listen(self.cur, self.player.duration())
            self.prof.event(self.cur, "finish")
            if self.sleep_eot: self.sleep_eot = False; self.note("Таймер сна: трек закончился"); return
            self.next(auto=True)
    def on_err(self, err, msg):
        if not self.cur: return
        print("player error:", err, msg)
        c = URL_CACHE.pop(self.cur["id"], None)
        if c:
            try: Path(c[0]).unlink()
            except OSError: pass
        self.fails += 1
        if self.fails >= 4:
            self.note("Не удаётся воспроизвести треки — проверьте VPN/интернет"); self.player.stop(); return
        self.note("Трек не открылся, пробую следующий"); self.next(auto=True)


def setup_font(app):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    for f in (base / "fonts").glob("*.[to]tf"): QFontDatabase.addApplicationFont(str(f))
    fam = ["Inter", "Manrope", "SF Pro Display", "Segoe UI Variable Text", "Segoe UI", "Roboto", "Noto Sans", "Helvetica Neue", "Arial"]
    f = QFont(); f.setPointSize(10)
    try: f.setFamilies(fam)
    except AttributeError: f.setFamily(fam[0])
    app.setFont(f)


def main():
    setup_logging(); clean_tmp()
    if sys.stderr: sys.stderr = _StderrFilter(sys.stderr)
    if not yt_dlp:
        print("ВНИМАНИЕ: yt-dlp не установлен — будет играть только превью. Установите: pip install yt-dlp")
    app = QApplication(sys.argv); app.setStyle("Fusion"); setup_font(app); app.setStyleSheet(STYLE)
    init_dispatcher(); install_crash_handler(); w = Main(); w.apply_theme(w.prof.d.get("theme", "Полночь"))
    if not w.prof.d["ready"]:
        dlg = Onboarding()
        if not dlg.exec(): return
        w.add_artists(dlg.sel); w.wavepage.rebuild()
    w.show(); QTimer.singleShot(700, w.after_start); sys.exit(app.exec())

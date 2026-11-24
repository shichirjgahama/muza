import json, time
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QIcon
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget)
from collections import Counter
from pathlib import Path
from config import ACCENT, SEEN
from core.utils import api, bg, load_pix, tr
from ui.icons import circle, ico
from ui.widgets import (
    BigPlay, ColumnChart, EmptyState, GradBar, Hero, TrackList, Visualizer, WaveCard, clear_layout, dur,
    rank_row, strip_btn)
from ui.widgets import page_header
from ui.dialogs import ImportDialog


CARDS = [
    ("Назад к привычному", "Только любимое", "familiar", None, "#2b6cb0,#63b3ed"),
    ("Встряхнуть Мою волну", "Новые открытия", "shake", None, "#6b46c1,#b794f4"),
    ("В дорогу", "Музыка для пути", "tag", "road trip driving", "#2c7a7b,#4fd1c5"),
    ("Тренироваться в ритме", "Заряд энергии", "tag", "workout gym", "#c05621,#f6ad55"),
    ("Хочется инди", "Инди и альтернатива", "tag", "indie", "#97266d,#f687b3"),
    ("Для фокуса", "Без отвлечений", "tag", "focus concentration", "#2d3748,#718096"),
    ("Спокойное", "Расслабиться", "tag", "chill relax", "#285e61,#81e6d9"),
    ("Весёлое", "Поднять настроение", "tag", "happy feel good", "#b7791f,#f6e05e"),
    ("Ночное", "Ночной вайб", "tag", "night drive", "#1a365d,#4c51bf"),
    ("Рок", "Гитары и драйв", "tag", "rock hits", "#742a2a,#fc8181"),
    ("Хип-хоп", "Ритм и текст", "tag", "hip hop", "#44337a,#9f7aea"),
    ("Электроника", "Танцпол", "tag", "electronic dance", "#2a4365,#00b5d8"),
    ("Джаз", "Тёплый звук", "tag", "jazz", "#5f370e,#d69e2e"),
]


class WavePage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main
        v = QVBoxLayout(self)
        top = QHBoxLayout(); v.addLayout(top)
        self.big = BigPlay(); self.big.clicked.connect(main.wave_toggle); top.addWidget(self.big)
        col = QVBoxLayout(); top.addLayout(col); top.addStretch()
        self.viz = Visualizer(); top.addWidget(self.viz)
        h = QLabel("Моя волна"); h.setObjectName("h1"); col.addStretch(); col.addWidget(h)
        self.sub = QLabel("Нажмите на круг — волна подстроится под ваш вкус")
        self.now = QLabel(""); self.now.setStyleSheet(f"color:{ACCENT}")
        col.addWidget(self.sub); col.addWidget(self.now)
        seg = QWidget(); sl = QHBoxLayout(seg); sl.setContentsMargins(0, 8, 0, 0); sl.setSpacing(6)
        lab = QLabel("Новизна:"); lab.setStyleSheet("color:#9aa0a6"); sl.addWidget(lab)
        self.segs = QButtonGroup(self); cur = main.prof.d.get("explore", 0.4)
        for nm, val in (("Привычное", .15), ("Баланс", .4), ("Новое", .7)):
            b = QPushButton(nm); b.setCheckable(True); b.setObjectName("seg"); b.setChecked(abs(cur - val) < .01)
            b.clicked.connect(lambda _, v=val: self.set_explore(v)); self.segs.addButton(b); sl.addWidget(b)
        sl.addStretch(); col.addWidget(seg); col.addStretch()
        v.addWidget(QLabel("Настроить волну"))
        sc = QScrollArea(); sc.setWidgetResizable(True)
        self.holder = QWidget(); self.grid = QGridLayout(self.holder)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft); sc.setWidget(self.holder); v.addWidget(sc)
        self.cards, self._cols = [], 0
        self.rebuild()
    def set_explore(self, v):
        self.main.prof.d["explore"] = v; self.main.prof.save(); self.main.note("Новизна волны обновлена")
    def rebuild(self):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w: w.deleteLater()
        self.cards = []
        arts = sorted(self.main.prof.d["artists"].items(), key=lambda kv: -kv[1]["w"])[:2]
        cards = CARDS[:2] + [(f"В стиле {a['name']}", "Артист и похожие", "artist", aid, f"#2b6cb0,{ACCENT}")
                             for aid, a in arts] + CARDS[2:]
        for i, (title, sub, mode, arg, grad) in enumerate(cards):
            c1, c2 = grad.split(","); b = WaveCard(title, sub, c1, c2, {"familiar": "heart", "shake": "wave", "artist": "user"}.get(mode, "note"))
            b.clicked.connect(lambda _, m=mode, a=arg, t=title: self.main.start_wave(m, a, t))
            self.cards.append(b)
        self._relayout(True)
    def _relayout(self, force=False):
        cols = max(1, (self.width() - 60) // 232)
        if not force and cols == self._cols: return
        self._cols = cols
        for w in self.cards: self.grid.removeWidget(w)
        for i, w in enumerate(self.cards): self.grid.addWidget(w, i // cols, i % cols)
    def resizeEvent(self, e):
        super().resizeEvent(e); self.viz.setVisible(self.width() > 920); self._relayout()


class ArtistPage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main; self.gen = 0; self.aid = None; self.name = ""
        v = QVBoxLayout(self)
        head = QHBoxLayout(); v.addLayout(head)
        self.photo = QLabel(); self.photo.setFixedSize(140, 140); head.addWidget(self.photo)
        col = QVBoxLayout(); head.addLayout(col); head.addStretch()
        self.title = QLabel(); self.title.setObjectName("h1"); self.fans = QLabel(); self.fans.setStyleSheet("color:#9aa0a6")
        row = QHBoxLayout()
        self.wave_b = QPushButton("  Включить волну по артисту"); self.wave_b.clicked.connect(self.wave)
        self.wave_b.setObjectName("accent"); self.wave_b.setIcon(ico("wave", "#06121c", "#06121c", 18))
        self.like_b = QPushButton("Добавить в мой вкус"); self.like_b.clicked.connect(self.add_taste); self.like_b.setObjectName("ghost")
        row.addWidget(self.wave_b); row.addWidget(self.like_b); row.addStretch()
        col.addStretch(); col.addWidget(self.title); col.addWidget(self.fans); col.addLayout(row); col.addStretch()
        lh = QHBoxLayout(); v.addLayout(lh)
        self.lst = QLabel("Популярное"); lh.addWidget(self.lst); lh.addStretch()
        pop = QPushButton("К популярному"); pop.clicked.connect(self.show_top); lh.addWidget(pop)
        self.tl = TrackList(main); self.tl.play.connect(main.play_list); v.addWidget(self.tl, 1)
        v.addWidget(QLabel("Альбомы")); self.albums = self._strip(v)
        v.addWidget(QLabel("Похожие артисты")); self.related = self._strip(v)
    def _strip(self, v):
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFixedHeight(150)
        sc.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget(); h = QHBoxLayout(w); h.setAlignment(Qt.AlignLeft); sc.setWidget(w); v.addWidget(sc); return h
    def open(self, aid):
        self.gen += 1; g = self.gen; self.aid = int(aid)
        self.title.setText("Загрузка..."); self.fans.setText(""); self.photo.clear()
        self.like_b.setText("Добавить в мой вкус"); self.lst.setText("Популярное")
        self.tl.skeleton(); clear_layout(self.albums); clear_layout(self.related)
        def work():
            return (api(f"/artist/{aid}"), self.main.rec.top(int(aid)),
                    api(f"/artist/{aid}/albums", limit=12).get("data", []),
                    api(f"/artist/{aid}/related", limit=10).get("data", []))
        def done(r):
            if r is None or g != self.gen: return
            a, top, albums, rel = r
            self.name = a.get("name", ""); self.title.setText(self.name)
            self.fans.setText(f"{a.get('nb_fan', 0):,} поклонников".replace(",", " "))
            pic = a.get("picture_big") or a.get("picture_medium")
            if pic: load_pix(pic, lambda p: g == self.gen and self.photo.setPixmap(circle(p, 140)))
            self.tl.set_tracks(top)
            for al in albums:
                b = strip_btn(al["title"], 80); b.setToolTip(al["title"])
                load_pix(al["cover_medium"], lambda p, b=b: b.setIcon(QIcon(p)))
                b.clicked.connect(lambda _, al=al: self.show_album(al)); self.albums.addWidget(b)
            for ra in rel:
                b = strip_btn(ra["name"], 80); b.setToolTip(ra["name"])
                load_pix(ra["picture_medium"], lambda p, b=b: b.setIcon(QIcon(circle(p, 80))))
                b.clicked.connect(lambda _, ra=ra: self.main.open_artist(ra["id"])); self.related.addWidget(b)
        bg(work, done)
    def show_top(self): self.tl.set_tracks(self.main.rec.top(self.aid)); self.lst.setText("Популярное")
    def show_album(self, al):
        def work():
            out = []
            for t in api(f"/album/{al['id']}/tracks", limit=60).get("data", []):
                t.setdefault("artist", {"id": self.aid, "name": self.name})
                x = tr(t); x["cover"] = al.get("cover_medium", ""); out.append(x)
            return out
        def done(r):
            if r is not None: self.tl.set_tracks(r); self.lst.setText(f"Альбом: {al['title']}")
        bg(work, done)
    def wave(self): self.main.start_wave("artist", self.aid, f"В стиле {self.name}")
    def add_taste(self):
        self.main.prof.bump(self.aid, self.name, 5.0); self.main.prof.save(); self.like_b.setText("В вашем вкусе")


class StatsPage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main
        v = QVBoxLayout(self); top = QHBoxLayout(); v.addLayout(top)
        h = QLabel("Итоги"); h.setObjectName("h1"); top.addWidget(h); top.addStretch()
        self.per = QComboBox(); self.per.addItems(["Всё время", "30 дней", "7 дней"])
        self.per.currentIndexChanged.connect(self.refresh); top.addWidget(self.per)
        sv = QPushButton("Сохранить как картинку"); sv.clicked.connect(self.save); top.addWidget(sv)
        self.content = QWidget(); self.lay = QVBoxLayout(self.content); self.lay.setAlignment(Qt.AlignTop)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setWidget(self.content); v.addWidget(sc)
    def add(self, w): self.lay.addWidget(w)
    def sec(self, text):
        l = QLabel(text); l.setStyleSheet("font-size:17px;font-weight:bold;margin-top:14px"); self.add(l)
    def save(self):
        p, _ = QFileDialog.getSaveFileName(self, "Сохранить итоги", str(Path.home() / "pymusic_itogi.png"), "PNG (*.png)")
        if p: self.content.grab().save(p)
    def card(self, icon, val, cap):
        c = QWidget(); c.setObjectName("card"); c.setAttribute(Qt.WA_StyledBackground, True)
        hl = QHBoxLayout(c); hl.setContentsMargins(16, 14, 16, 14)
        ic = QLabel(); ic.setPixmap(ico(icon, ACCENT, ACCENT, 28).pixmap(28, 28)); hl.addWidget(ic)
        col = QVBoxLayout(); n = QLabel(val); n.setStyleSheet("font-size:22px;font-weight:bold")
        cp = QLabel(cap); cp.setStyleSheet("color:#9aa0a6"); col.addWidget(n); col.addWidget(cp)
        hl.addLayout(col); hl.addStretch(); return c
    def refresh(self):
        d = self.main.prof.d; h = d.get("history", [])
        days = (None, 30, 7)[self.per.currentIndex()]
        if days: cut_ = time.time() - days * 86400; h = [x for x in h if x["ts"] >= cut_]
        clear_layout(self.lay)
        if not h:
            es = EmptyState("chart", "Пока нет истории", "Послушайте несколько треков (минимум 10 секунд каждый).")
            es.setMinimumHeight(380); self.add(es); return
        key = ("stats", self.per.currentIndex()); anim = key not in SEEN; SEEN.add(key)
        by_artist = Counter(x["artist"] for x in h); by_track = Counter((x["title"], x["artist"]) for x in h)
        name, cnt = by_artist.most_common(1)[0]; total = sum(x["ms"] for x in h)
        hero = Hero("#0ea5e9", "#6d28d9"); hl = hero.lay
        pic = QLabel(); pic.setFixedSize(110, 110); hl.addWidget(pic)
        cover = next((x["cover"] for x in reversed(h) if x["artist"] == name), "")
        if cover: load_pix(cover, lambda p: pic.setPixmap(circle(p, 110)))
        col = QVBoxLayout(); hl.addLayout(col); hl.addStretch(); col.addStretch()
        for text, css in (("АРТИСТ ПЕРИОДА", "color:rgba(255,255,255,0.8);font-weight:bold;font-size:12px"),
                          (name, "color:white;font-size:32px;font-weight:bold"),
                          (f"{cnt} прослушиваний  ·  {dur(total)} музыки", "color:rgba(255,255,255,0.85)")):
            l = QLabel(text); l.setStyleSheet(css); col.addWidget(l)
        col.addStretch(); self.add(hero)
        cards = QWidget(); cl = QHBoxLayout(cards); cl.setContentsMargins(0, 8, 0, 0)
        for ic, val, cap in (("wave", str(len(h)), "прослушиваний"), ("chart", dur(total), "время"),
                             ("user", str(len(by_artist)), "артистов"), ("heart", str(len(d["likes"])), "в любимом")):
            cl.addWidget(self.card(ic, val, cap))
        self.add(cards)
        self.sec("Топ артистов"); mx = by_artist.most_common(1)[0][1]
        for i, (n_, c_) in enumerate(by_artist.most_common(5), 1): self.add(rank_row(i, n_, c_ / mx, f"{c_}×", animate=anim))
        self.sec("Топ треков"); mt = by_track.most_common(1)[0][1]
        for i, ((t_, a_), c_) in enumerate(by_track.most_common(5), 1):
            self.add(rank_row(i, f"{t_} — {a_}", c_ / mt, f"{c_}×", 330, anim))
        parts = {"Ночь": 0, "Утро": 0, "День": 0, "Вечер": 0}; keys = list(parts)
        for x in h: parts[keys[time.localtime(x["ts"]).tm_hour // 6]] += 1
        self.sec(f"Когда вы слушаете  ·  чаще всего: {max(parts, key=parts.get).lower()}")
        self.add(ColumnChart(list(parts.items()), anim))


class PlaylistsPage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main; self.cur = None
        v = QVBoxLayout(self); v.addWidget(page_header("Плейлисты", "Ваши подборки"))
        top = QHBoxLayout(); v.addLayout(top)
        self.name = QLineEdit(); self.name.setPlaceholderText("Название нового плейлиста")
        self.name.returnPressed.connect(self.create); top.addWidget(self.name)
        b = QPushButton("Создать"); b.clicked.connect(self.create); top.addWidget(b)
        imp = QPushButton("Импорт..."); imp.clicked.connect(lambda: ImportDialog(main).exec()); top.addWidget(imp)
        body = QHBoxLayout(); v.addLayout(body, 1)
        left = QVBoxLayout(); body.addLayout(left)
        self.pl = QListWidget(); self.pl.setFixedWidth(240); self.pl.currentTextChanged.connect(self.open); left.addWidget(self.pl)
        ex = QPushButton("Экспорт плейлиста"); ex.clicked.connect(self.export); left.addWidget(ex)
        d = QPushButton("Удалить плейлист"); d.clicked.connect(self.delete); left.addWidget(d)
        self.tl = TrackList(main); self.tl.mode = "playlist"; self.tl.play.connect(main.play_list)
        body.addWidget(self.tl.wrap("folder", "Выберите или создайте плейлист",
                                    "Перетащите сюда трек из поиска или «Любимого», либо правый клик по треку."), 1)
    def refresh(self):
        pls = self.main.prof.d["playlists"]
        self.pl.blockSignals(True); self.pl.clear(); self.pl.addItems(list(pls)); self.pl.blockSignals(False)
        if self.cur in pls: self.pl.setCurrentRow(list(pls).index(self.cur))
        else: self.cur = None
        self.tl.set_tracks(pls.get(self.cur, []))
    def create(self):
        n = self.name.text().strip(); pls = self.main.prof.d["playlists"]
        if n and n not in pls:
            pls[n] = []; self.main.prof.save(); self.cur = n; self.name.clear(); self.refresh(); self.main.refresh_bars()
    def export(self):
        pls = self.main.prof.d["playlists"]
        if not self.cur or self.cur not in pls: self.main.note("Сначала выберите плейлист"); return
        p, _ = QFileDialog.getSaveFileName(self, "Экспорт", str(Path.home() / f"{self.cur}.txt"),
                                           "Текст (*.txt);;JSON (*.json);;M3U (*.m3u)")
        if not p: return
        tracks = pls[self.cur]; link = lambda t: f"https://www.deezer.com/track/{t['id']}"
        if p.lower().endswith(".json"):
            text = json.dumps({"name": self.cur, "tracks": [{"artist": t["artist"], "title": t["title"], "link": link(t)}
                                                            for t in tracks]}, ensure_ascii=False, indent=2)
        elif p.lower().endswith(".m3u"):
            text = "#EXTM3U\n" + "".join(f"#EXTINF:{t.get('duration', 0)},{t['artist']} - {t['title']}\n{link(t)}\n" for t in tracks)
        else:
            text = f"{self.cur}\n\n" + "\n".join(f"{i}. {t['artist']} — {t['title']}   {link(t)}" for i, t in enumerate(tracks, 1))
        Path(p).write_text(text, "utf-8"); self.main.note("Плейлист экспортирован")
    def open(self, n): self.cur = n or None; self.tl.set_tracks(self.main.prof.d["playlists"].get(self.cur, []))
    def delete(self):
        if self.cur:
            self.main.prof.d["playlists"].pop(self.cur, None); self.main.prof.save()
            self.cur = None; self.refresh(); self.main.refresh_bars()


class TastePage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main
        v = QVBoxLayout(self)
        hero = Hero("#2563eb", "#9333ea", 130); col = QVBoxLayout(); hero.lay.addLayout(col); hero.lay.addStretch()
        t = QLabel("Мой вкус"); t.setStyleSheet("color:white;font-size:32px;font-weight:bold")
        self.info = QLabel(); self.info.setStyleSheet("color:rgba(255,255,255,0.85)")
        col.addStretch(); col.addWidget(t); col.addWidget(self.info); col.addStretch(); v.addWidget(hero)
        self.box = QVBoxLayout(); self.box.setAlignment(Qt.AlignTop)
        w = QWidget(); w.setLayout(self.box)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setWidget(w); v.addWidget(sc)
        rb = QPushButton("Сбросить вкус и выбрать артистов заново"); rb.clicked.connect(main.reset_profile); v.addWidget(rb)
    def _fetch(self, aid, a, lab):
        def done(u):
            if u: a["pic"] = u; self.main.prof.save(); load_pix(u, lambda p: lab.setPixmap(circle(p, 44)))
        bg(lambda: api(f"/artist/{aid}").get("picture_small"), done)
    def refresh(self):
        d = self.main.prof.d; clear_layout(self.box); anim = "taste" not in SEEN; SEEN.add("taste")
        arts = sorted(d["artists"].items(), key=lambda kv: -kv[1]["w"])
        self.info.setText(f"Артистов: {len(arts)}   ·   Лайков: {len(d['likes'])}   ·   Дизлайков: {len(d['dislikes'])}")
        mx = max([a["w"] for _, a in arts] + [1])
        for i, (aid, a) in enumerate(arts[:15], 1):
            row = QWidget(); hl = QHBoxLayout(row); hl.setContentsMargins(0, 4, 0, 4)
            pic = QLabel(); pic.setFixedSize(44, 44); hl.addWidget(pic)
            if a.get("pic"): load_pix(a["pic"], lambda p, l=pic: l.setPixmap(circle(p, 44)))
            else: self._fetch(aid, a, pic)
            n = QLabel(); n.setFixedWidth(200); n.setText(QFontMetrics(n.font()).elidedText(a["name"], Qt.ElideRight, 200))
            hl.addWidget(n); neg = a["w"] < 0
            hl.addWidget(GradBar(min(1.0, abs(a["w"]) / 10) if neg else a["w"] / mx, neg, anim), 1)
            sc = QLabel(f"{a['w']:+.1f}"); sc.setFixedWidth(60); sc.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            sc.setStyleSheet("color:#ff6b6b" if neg else "color:#9aa0a6"); hl.addWidget(sc); self.box.addWidget(row)


class NewReleasesPage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main; self.ts = 0; self.albums = []
        v = QVBoxLayout(self); top = QHBoxLayout(); v.addLayout(top)
        top.addWidget(page_header("Новинки", "Свежие релизы ваших любимых артистов")); top.addStretch()
        rb = QPushButton("Обновить"); rb.clicked.connect(lambda: self.refresh(True)); top.addWidget(rb)
        body = QHBoxLayout(); v.addLayout(body, 1)
        self.al = QListWidget(); self.al.setFixedWidth(360); self.al.currentRowChanged.connect(self.open_album); body.addWidget(self.al)
        self.tl = TrackList(main); self.tl.play.connect(main.play_list)
        body.addWidget(self.tl.wrap("sparkle", "Выберите релиз", "Слева — новые альбомы и синглы за последние полгода."), 1)
    def refresh(self, force=False):
        if not force and self.albums and time.time() - self.ts < 3600: return
        arts = [(aid, a) for aid, a in sorted(self.main.prof.d["artists"].items(), key=lambda kv: -kv[1]["w"]) if a["w"] > 0][:12]
        self.al.clear(); self.al.addItem("Загрузка...")
        def work():
            out, seen = [], set()
            for aid, a in arts:
                try: data = api(f"/artist/{aid}/albums", limit=10).get("data", [])
                except Exception: continue
                for al in data:
                    if al["id"] in seen: continue
                    seen.add(al["id"]); al["_artist"] = a["name"]; al["_aid"] = int(aid); out.append(al)
            cutoff = time.strftime("%Y-%m-%d", time.localtime(time.time() - 180 * 86400))
            out = [x for x in out if (x.get("release_date") or "") >= cutoff]
            out.sort(key=lambda x: x.get("release_date") or "", reverse=True); return out[:60]
        def done(r):
            self.al.clear()
            if r is None: self.al.addItem("Не удалось загрузить (сеть/VPN)"); return
            self.albums = r; self.ts = time.time()
            if not r: self.al.addItem("Новых релизов пока нет"); return
            for x in r: self.al.addItem(f"{x['title']} — {x['_artist']}\n{x.get('release_date', '')}")
        bg(work, done)
    def open_album(self, row):
        if not 0 <= row < len(self.albums): return
        al = self.albums[row]; self.tl.skeleton()
        def work():
            out = []
            for t in api(f"/album/{al['id']}/tracks", limit=60).get("data", []):
                t.setdefault("artist", {"id": al["_aid"], "name": al["_artist"]})
                x = tr(t); x["cover"] = al.get("cover_medium", ""); out.append(x)
            return out
        bg(work, lambda r: self.tl.set_tracks(r or []) if row == self.al.currentRow() else None)


class QueuePage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main
        v = QVBoxLayout(self); v.addWidget(page_header("Очередь", "Что сыграет дальше"))
        self.now = QLabel(); self.now.setStyleSheet(f"color:{ACCENT};font-weight:bold"); v.addWidget(self.now)
        top = QHBoxLayout(); v.addLayout(top)
        self.cnt = QLabel(); self.cnt.setStyleSheet("color:#9aa0a6"); top.addWidget(self.cnt); top.addStretch()
        sh = QPushButton("Перемешать"); sh.clicked.connect(main.queue_shuffle); top.addWidget(sh)
        cl = QPushButton("Очистить"); cl.clicked.connect(main.queue_clear); top.addWidget(cl)
        self.tl = TrackList(main); self.tl.mode = "queue"
        self.tl.play.connect(lambda tracks, i: main.play_idx(main.idx + 1 + i))
        v.addWidget(self.tl.wrap("note", "Очередь пуста",
                                 "Запустите волну или добавьте треки: правый клик по треку → «Добавить в очередь»."), 1)
    def refresh(self):
        m = self.main; up = m.queue[m.idx + 1:] if m.idx >= 0 else list(m.queue)
        self.now.setText(f"Сейчас играет: {m.cur['artist']} — {m.cur['title']}" if m.cur else "Ничего не играет")
        self.cnt.setText(f"Далее: {len(up)}" + ("   ·   волна подбирает новые треки сама" if m.wave else ""))
        self.tl.set_tracks(up)


class HistoryPage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main
        v = QVBoxLayout(self); top = QHBoxLayout(); v.addLayout(top)
        h = QLabel("История"); h.setObjectName("h1"); top.addWidget(h); top.addStretch()
        cl = QPushButton("Очистить историю"); cl.clicked.connect(self.clear); top.addWidget(cl)
        self.tl = TrackList(main); self.tl.mode = "history"; self.tl.play.connect(main.play_list)
        v.addWidget(self.tl.wrap("clock", "История пуста",
                                 "Здесь появятся треки, которые вы слушали дольше 10 секунд."), 1)
    def when(self, ts):
        t = time.localtime(ts); now = time.localtime()
        if (t.tm_year, t.tm_yday) == (now.tm_year, now.tm_yday): return time.strftime("сегодня %H:%M", t)
        if time.time() - ts < 2 * 86400 and t.tm_yday == now.tm_yday - 1: return time.strftime("вчера %H:%M", t)
        return time.strftime("%d.%m %H:%M", t)
    def refresh(self):
        h = self.main.prof.d.get("history", [])[-200:][::-1]
        self.tl.set_tracks([{**x, "duration": 0, "sub": f"{x['artist']}  ·  {self.when(x['ts'])}"} for x in h])
    def clear(self):
        yes = QMessageBox.StandardButton.Yes
        if QMessageBox.question(self, "История", "Очистить историю? Раздел «Итоги» тоже обнулится.") == yes:
            self.main.prof.d["history"] = []; self.main.prof.save(); self.refresh(); self.main.note("История очищена")


class VKMyPage(QWidget):

    def __init__(self, main):
        super().__init__(); self.main = main
        self.total = 0; self.next_offset = 0
        v = QVBoxLayout(self); top = QHBoxLayout(); v.addLayout(top)
        top.addWidget(page_header("Моя музыка VK", "Только ваша библиотека — по токену из .env"))
        top.addStretch()
        self.limit = QLineEdit("150"); self.limit.setFixedWidth(60); top.addWidget(self.limit)
        load = QPushButton("Загрузить"); load.clicked.connect(lambda: self.fetch(0)); top.addWidget(load)
        self.more = QPushButton("Ещё"); self.more.clicked.connect(lambda: self.fetch(self.next_offset))
        self.more.hide(); top.addWidget(self.more)
        self.info = QLabel(""); v.addWidget(self.info)
        self.tl = TrackList(main); self.tl.play.connect(main.play_list)
        v.addWidget(self.tl.wrap("wave", "Ваша музыка в VK",
                                 "Нажмите «Загрузить», чтобы прочитать личную библиотеку."), 1)

    def fetch(self, offset):
        def work():
            try: limit = int(self.limit.text())
            except ValueError: limit = 150
            return api("/vk/my", limit=limit, offset=offset)
        bg(work, self.apply_result)

    def apply_result(self, r):
        if not r: return
        if r.get("error"):
            self.info.setText(r["error"]); return
        items = r.get("data") or []
        tracks = (self.tl.tracks + items) if self.next_offset else items
        self.tl.set_tracks(tracks)
        self.total = r.get("total") or len(tracks)
        self.next_offset = r.get("next_offset") or len(tracks)
        left = max(0, self.total - self.next_offset)
        self.info.setText(f"Показано {len(tracks)} из {self.total}" + (f" · осталось {left}" if left else ""))
        self.more.setVisible(left > 0)


class VKPlaylistsPage(QWidget):

    def __init__(self, main):
        super().__init__(); self.main = main; self.items = []
        v = QVBoxLayout(self); top = QHBoxLayout(); v.addLayout(top)
        top.addWidget(page_header("Плейлисты VK", "Ваши плейлисты из личного аккаунта"))
        top.addStretch()
        refresh = QPushButton("Обновить"); refresh.clicked.connect(self.refresh); top.addWidget(refresh)
        body = QHBoxLayout(); v.addLayout(body, 1)
        self.pl = QListWidget(); self.pl.setFixedWidth(360)
        self.pl.currentRowChanged.connect(self.open_playlist); body.addWidget(self.pl)
        self.tl = TrackList(main); self.tl.play.connect(main.play_list)
        body.addWidget(self.tl.wrap("folder", "Выберите плейлист",
                                    "Слева — ваши плейлисты VK, справа — их треки."), 1)
        self.info = QLabel(""); v.addWidget(self.info)

    def refresh(self):
        bg(lambda: api("/vk/playlists"), self.on_list)

    def on_list(self, r):
        self.pl.clear(); self.items = (r or {}).get("data") or []
        if (r or {}).get("error"):
            self.info.setText(r["error"]); return
        if not self.items:
            self.pl.addItem("Плейлистов нет или нет доступа"); return
        for item in self.items:
            self.pl.addItem(f"{item['title']}  ·  {item['count']} треков")

    def open_playlist(self, row):
        if not 0 <= row < len(self.items): return
        item = self.items[row]
        self.tl.skeleton()
        bg(lambda: api(f"/vk/playlist/{item['id']}"), self.on_tracks)

    def on_tracks(self, r):
        if not r: return
        if r.get("error"):
            self.info.setText(r["error"]); return
        tracks = r.get("data") or []
        self.tl.set_tracks(tracks)
        self.info.setText(f"{r.get('title') or 'Плейлист'}: {len(tracks)} из {r.get('total', len(tracks))}")

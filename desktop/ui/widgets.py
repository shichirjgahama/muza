import json, math, random
from PySide6.QtCore import (
    QByteArray, QEasingCurve, QMimeData, QPointF, QPropertyAnimation, QRectF, QSize, QTimer,
    QVariantAnimation, Qt, Signal)
from PySide6.QtGui import (
    QColor, QDrag, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
    QTextOption)
from PySide6.QtWidgets import (
    QAbstractButton, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QStackedWidget, QStyle, QStyledItemDelegate, QToolButton, QVBoxLayout, QWidget)
from config import ACCENT, ACCENT_DK, ACCENT_HI, ACCENT_LO, MIME
from core.utils import load_pix
from ui.icons import draw_icon, ico, rounded
from ui.theme import T


def acc(alpha=255):

    c = QColor(ACCENT); c.setAlpha(alpha); return c


class IconBtn(QAbstractButton):
    def __init__(self, name, size=22, accent=False):
        super().__init__(); self.name, self.sz, self.accent, self.on, self.k = name, size, accent, False, 0.0
        d = size + (26 if accent else 18); self.setFixedSize(d, d); self.setCursor(Qt.PointingHandCursor)
        self.a = QVariantAnimation(self); self.a.setDuration(140); self.a.valueChanged.connect(self._v)
        self.pk = 1.0; self.pop_a = QVariantAnimation(self); self.pop_a.setDuration(560)
        self.pop_a.setStartValue(0.0); self.pop_a.setEndValue(1.0); self.pop_a.setEasingCurve(QEasingCurve.OutElastic)
        self.pop_a.valueChanged.connect(self._pv)
    def _v(self, v): self.k = v; self.update()
    def _go(self, end): self.a.stop(); self.a.setStartValue(self.k); self.a.setEndValue(end); self.a.start()
    def enterEvent(self, e): self._go(1.0)
    def leaveEvent(self, e): self._go(0.0)
    def _pv(self, v): self.pk = v; self.update()
    def pop(self): self.pop_a.stop(); self.pop_a.start()
    def set_icon(self, name, on=False): self.name, self.on = name, on; self.update()
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        p.translate(c); sc = (1 + .12 * self.k) * (1.45 - .45 * self.pk); p.scale(sc, sc); p.translate(-c)
        if self.accent:
            p.setPen(Qt.NoPen); p.setBrush(QColor(ACCENT).lighter(100 + int(12 * self.k)))
            r = min(self.width(), self.height()) / 2 - 1; p.drawEllipse(c, r, r); col = QColor("#ffffff")
        elif self.on: col = QColor(ACCENT)
        else: g = int(184 + 71 * self.k); col = QColor(g, g, min(255, g + 12))
        draw_icon(p, self.name, QRectF(c.x() - self.sz / 2, c.y() - self.sz / 2, self.sz, self.sz), col)


class TrackDelegate(QStyledItemDelegate):
    def __init__(self, view):
        super().__init__(view); self.view = view
        self.f1 = QFont(); self.f1.setPixelSize(14); self.f1.setBold(True)
        self.f2 = QFont(); self.f2.setPixelSize(12)
        self.heart = ico("heart_fill", ACCENT, ACCENT, 16).pixmap(16, 16)
        self.playp = ico("play", "#ffffff", "#ffffff", 20).pixmap(20, 20)
    def sizeHint(self, o, i): return QSize(0, 64)
    def _skel(self, p, o):
        p.save(); p.setRenderHint(QPainter.Antialiasing); r = QRectF(o.rect).adjusted(2, 2, -2, -2)
        W = max(r.width(), 1.0); sx = r.x() + (self.view.shim * 1.6 - 0.3) * W - 120
        g = QLinearGradient(sx, 0, sx + 240, 0)
        g.setColorAt(0, QColor(T("#1a1c21"))); g.setColorAt(.5, QColor(T("#2d313a"))); g.setColorAt(1, QColor(T("#1a1c21")))
        x, y = r.x() + 8, r.y() + (r.height() - 48) / 2
        p.setPen(Qt.NoPen); p.setBrush(g); p.drawRoundedRect(QRectF(x, y, 48, 48), 8, 8)
        p.drawRoundedRect(QRectF(x + 62, r.y() + 16, W * .35, 12), 6, 6)
        p.drawRoundedRect(QRectF(x + 62, r.y() + 36, W * .2, 10), 5, 5); p.restore()
    def paint(self, p, o, idx):
        n = idx.data(Qt.UserRole)
        if n == -1: self._skel(p, o); return
        if n is None or n >= len(self.view.tracks): return
        t = self.view.tracks[n]; p.save(); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(o.rect).adjusted(2, 2, -2, -2)
        hov = bool(o.state & QStyle.State_MouseOver); sel = bool(o.state & QStyle.State_Selected)
        if sel or hov: p.setPen(Qt.NoPen); p.setBrush(QColor(T("#1d3a52" if sel else "#1a1c21"))); p.drawRoundedRect(r, 10, 10)
        cx, cy = r.x() + 8, r.y() + (r.height() - 48) / 2; pix = idx.data(Qt.DecorationRole)
        if pix: p.drawPixmap(QPointF(cx, cy), pix)
        else: p.setPen(Qt.NoPen); p.setBrush(QColor(T("#23262d"))); p.drawRoundedRect(QRectF(cx, cy, 48, 48), 8, 8)
        if hov:
            k = self.view.hov_k if idx.row() == self.view.hover_row else 1.0
            p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, int(70 * k))); p.drawRoundedRect(QRectF(cx, cy, 48, 48), 8, 8)
            p.setOpacity(0.9 * k); p.drawPixmap(QPointF(cx + 14, cy + 14), self.playp); p.setOpacity(1.0)
        right = r.right() - 12; d = t.get("duration", 0)
        if d:
            p.setFont(self.f2); p.setPen(QColor("#9aa0a6"))
            p.drawText(QRectF(right - 50, r.y(), 50, r.height()), Qt.AlignVCenter | Qt.AlignRight, f"{d // 60}:{d % 60:02d}"); right -= 60
        if self.view.main.prof.is_liked(t):
            p.drawPixmap(QPointF(right - 16, r.y() + (r.height() - 16) / 2), self.heart); right -= 30
        x = cx + 62; w = int(right - x)
        p.setFont(self.f1); p.setPen(QColor(T("#fefefe")))
        p.drawText(QPointF(x, r.y() + 26), QFontMetrics(self.f1).elidedText(t["title"], Qt.ElideRight, w))
        p.setFont(self.f2); p.setPen(QColor("#9aa0a6"))
        p.drawText(QPointF(x, r.y() + 45), QFontMetrics(self.f2).elidedText(t.get("sub") or t["artist"], Qt.ElideRight, w)); p.restore()


class GradBar(QWidget):
    def __init__(self, frac, neg=False, animate=True):
        super().__init__(); self.frac = max(0.0, min(1.0, frac)); self.neg = neg; self.k = 0.0 if animate else 1.0
        self.setFixedHeight(10); self.setMinimumWidth(80)
        self.a = QVariantAnimation(self); self.a.setDuration(650); self.a.setStartValue(0.0); self.a.setEndValue(1.0)
        self.a.setEasingCurve(QEasingCurve.OutCubic); self.a.valueChanged.connect(self._v)
        if animate: self.a.start()
    def _v(self, v): self.k = v; self.update()
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect())
        p.setPen(Qt.NoPen); p.setBrush(QColor(T("#23262d"))); p.drawRoundedRect(r, 5, 5)
        w = r.width() * self.frac * self.k
        if w > 0:
            g = QLinearGradient(0, 0, r.width(), 0)
            if self.neg: g.setColorAt(0, QColor("#ff6b6b")); g.setColorAt(1, QColor("#ff9f6b"))
            else: g.setColorAt(0, QColor(ACCENT_LO)); g.setColorAt(1, QColor(ACCENT_HI))
            p.setBrush(g); p.drawRoundedRect(QRectF(0, 0, max(w, 10), r.height()), 5, 5)


class ColumnChart(QWidget):
    def __init__(self, items, animate=True):
        super().__init__(); self.items = items; self.k = 0.0 if animate else 1.0; self.setFixedHeight(200)
        self.a = QVariantAnimation(self); self.a.setDuration(750); self.a.setStartValue(0.0); self.a.setEndValue(1.0)
        self.a.setEasingCurve(QEasingCurve.OutCubic); self.a.valueChanged.connect(self._v)
        if animate: self.a.start()
    def _v(self, v): self.k = v; self.update()
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        n = len(self.items); mx = max(v for _, v in self.items) or 1
        W, H = self.width(), self.height(); cw = W / n; bw = min(80, cw * .5)
        for i, (lab, val) in enumerate(self.items):
            x = i * cw + (cw - bw) / 2; hh = max((H - 60) * val / mx * self.k, 4); top = H - 28 - hh
            best = val == mx; g = QLinearGradient(0, top, 0, H - 28)
            g.setColorAt(0, QColor(ACCENT if best else ACCENT_DK)); g.setColorAt(1, QColor(ACCENT_DK if best else T("#1d3a52")))
            p.setPen(Qt.NoPen); p.setBrush(g); p.drawRoundedRect(QRectF(x, top, bw, hh), 9, 9)
            p.setPen(QColor(T("#e8eaed"))); p.drawText(QRectF(i * cw, top - 24, cw, 20), Qt.AlignCenter, str(val))
            p.setPen(QColor("#9aa0a6")); p.drawText(QRectF(i * cw, H - 24, cw, 20), Qt.AlignCenter, lab)


class Hero(QWidget):
    def __init__(self, c1, c2, h=150):
        super().__init__(); self.c1, self.c2 = QColor(c1), QColor(c2); self.setFixedHeight(h)
        self.lay = QHBoxLayout(self); self.lay.setContentsMargins(28, 14, 28, 14)
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect())
        g = QLinearGradient(r.topLeft(), r.bottomRight()); g.setColorAt(0, self.c1); g.setColorAt(1, self.c2)
        path = QPainterPath(); path.addRoundedRect(r, 20, 20); p.setClipPath(path); p.fillPath(path, g)
        p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 24)); p.drawEllipse(QPointF(r.right() - 60, r.top() + 10), 120, 120)
        p.setBrush(QColor(255, 255, 255, 14)); p.drawEllipse(QPointF(r.right() - 230, r.bottom()), 90, 90)


class WaveCard(QAbstractButton):
    def __init__(self, title, sub, c1, c2, icon="note"):
        super().__init__(); self.t, self.s, self.c1, self.c2, self.k = title, sub, QColor(c1), QColor(c2), 0.0
        self.icon = icon
        self.setFixedSize(214, 122); self.setCursor(Qt.PointingHandCursor)
        self.a = QVariantAnimation(self); self.a.setDuration(170); self.a.valueChanged.connect(self._v)
    def _v(self, v): self.k = v; self.update()
    def _go(self, end): self.a.stop(); self.a.setStartValue(self.k); self.a.setEndValue(end); self.a.start()
    def enterEvent(self, e): self._go(1.0)
    def leaveEvent(self, e): self._go(0.0)
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2); p.translate(c); sc = 1 + .05 * self.k; p.scale(sc, sc); p.translate(-c)
        r = QRectF(7, 7, self.width() - 14, self.height() - 14)
        if self.k > 0: p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, int(80 * self.k))); p.drawRoundedRect(r.translated(0, 5), 20, 20)
        lt = 100 + int(12 * self.k); g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, self.c1.lighter(lt)); g.setColorAt(1, self.c2.lighter(lt))
        path = QPainterPath(); path.addRoundedRect(r, 20, 20); p.setClipPath(path); p.fillPath(path, g)
        p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 32)); p.drawEllipse(QPointF(r.right() - 14, r.top() + 8), 46, 46)
        p.setBrush(QColor(255, 255, 255, 18)); p.drawEllipse(QPointF(r.right() - 64, r.bottom()), 40, 40)
        draw_icon(p, self.icon, QRectF(r.right() - 50, r.top() + 14, 34, 34), QColor(255, 255, 255, 190))
        f = QFont(self.font()); f.setPixelSize(16); f.setBold(True); p.setFont(f); p.setPen(QColor("white"))
        opt = QTextOption(Qt.AlignLeft | Qt.AlignTop); opt.setWrapMode(QTextOption.WordWrap)
        p.drawText(QRectF(r.x() + 14, r.y() + 12, r.width() - 40, 54), self.t, opt)
        f.setPixelSize(12); f.setBold(False); p.setFont(f); p.setPen(QColor(255, 255, 255, 205))
        p.drawText(QRectF(r.x() + 14, r.bottom() - 30, r.width() - 28, 20), Qt.AlignLeft | Qt.AlignVCenter, self.s)


class BigPlay(QAbstractButton):
    def __init__(self):
        super().__init__(); self.setFixedSize(176, 176); self.setCursor(Qt.PointingHandCursor)
        self.playing, self.ph, self.k = False, 0.0, 0.0
        self.pulse = QVariantAnimation(self); self.pulse.setDuration(2200); self.pulse.setStartValue(0.0)
        self.pulse.setEndValue(1.0); self.pulse.setLoopCount(-1); self.pulse.valueChanged.connect(self._p)
        self.hv = QVariantAnimation(self); self.hv.setDuration(160); self.hv.valueChanged.connect(self._h)
    def _p(self, v): self.ph = v; self.update()
    def _h(self, v): self.k = v; self.update()
    def _go(self, end): self.hv.stop(); self.hv.setStartValue(self.k); self.hv.setEndValue(end); self.hv.start()
    def enterEvent(self, e): self._go(1.0)
    def leaveEvent(self, e): self._go(0.0)
    def set_playing(self, on):
        self.playing = on
        if on: self.pulse.start()
        else: self.pulse.stop(); self.ph = 0.0; self.update()
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2); R = 54 * (1 + .05 * self.k)
        if self.playing:
            for off in (0.0, 0.5):
                t = (self.ph + off) % 1.0; rad = R + t * 28
                p.setPen(QPen(acc(int(110 * (1 - t))), 2)); p.setBrush(Qt.NoBrush); p.drawEllipse(c, rad, rad)
        gl = QRadialGradient(c, R + 22); gl.setColorAt(0.6, acc(90)); gl.setColorAt(1, acc(0))
        p.setPen(Qt.NoPen); p.setBrush(gl); p.drawEllipse(c, R + 22, R + 22)
        g = QLinearGradient(c.x() - R, c.y() - R, c.x() + R, c.y() + R); g.setColorAt(0, QColor(ACCENT_LO)); g.setColorAt(1, QColor(ACCENT))
        p.setBrush(g); p.drawEllipse(c, R, R)
        draw_icon(p, "pause" if self.playing else "play", QRectF(c.x() - 21, c.y() - 21, 42, 42), QColor("white"))


def rank_row(i, name, frac, text, w=250, animate=True):
    row = QWidget(); hl = QHBoxLayout(row); hl.setContentsMargins(0, 3, 0, 3)
    r = QLabel(str(i)); r.setFixedWidth(22); r.setStyleSheet(f"color:{ACCENT};font-weight:bold"); hl.addWidget(r)
    n = QLabel(); n.setFixedWidth(w); n.setText(QFontMetrics(n.font()).elidedText(name, Qt.ElideRight, w)); hl.addWidget(n)
    hl.addWidget(GradBar(frac, False, animate), 1)
    t = QLabel(text); t.setFixedWidth(56); t.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    t.setStyleSheet("color:#9aa0a6"); hl.addWidget(t); return row


class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent); self.setObjectName("toast"); self.setAlignment(Qt.AlignCenter); self.hide()
        self.eff = QGraphicsOpacityEffect(self); self.eff.setOpacity(0.0); self.setGraphicsEffect(self.eff)
        self.anim = QPropertyAnimation(self.eff, b"opacity", self); self.anim.setDuration(240)
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(2300)
        self.timer.timeout.connect(self._out); self.anim.finished.connect(self._fin); self.hiding = False
    def show_text(self, text):
        self.setText(text); self.adjustSize(); self.resize(self.width() + 40, 40)
        p = self.parentWidget(); self.move((p.width() - self.width()) // 2, p.height() - 140)
        self.hiding = False; self.show(); self.raise_()
        self.anim.stop(); self.anim.setStartValue(self.eff.opacity()); self.anim.setEndValue(1.0); self.anim.start()
        self.timer.start()
    def _out(self):
        self.hiding = True; self.anim.stop(); self.anim.setStartValue(self.eff.opacity()); self.anim.setEndValue(0.0); self.anim.start()
    def _fin(self):
        if self.hiding: self.hide()


class FadeCover(QWidget):
    def __init__(self, size=60):
        super().__init__(); self.setFixedSize(size, size); self.old = self.new = None; self.k = 1.0
        self.a = QVariantAnimation(self); self.a.setDuration(340); self.a.setStartValue(0.0); self.a.setEndValue(1.0)
        self.a.valueChanged.connect(self._v); self.setContextMenuPolicy(Qt.CustomContextMenu)
    def _v(self, v): self.k = v; self.update()
    def set_pixmap(self, pm): self.old = self.new; self.new = pm; self.a.stop(); self.a.start()
    def clear(self): self.old = self.new; self.new = None; self.a.stop(); self.a.start()
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor(T("#23262d"))); p.drawRoundedRect(QRectF(self.rect()), 10, 10)
        if self.new is None:
            if self.old is not None: p.setOpacity(1 - self.k); p.drawPixmap(0, 0, self.old)
        else:
            if self.old is not None: p.drawPixmap(0, 0, self.old)
            p.setOpacity(self.k); p.drawPixmap(0, 0, self.new)


class EmptyState(QWidget):
    def __init__(self, icon, title, sub):
        super().__init__(); v = QVBoxLayout(self); v.setAlignment(Qt.AlignCenter); v.setSpacing(10)
        self.ic = QLabel(); self.ic.setAlignment(Qt.AlignCenter); self.ic.setPixmap(ico(icon, "#3a5470", "#3a5470", 64).pixmap(64, 64))
        self.t = QLabel(title); self.t.setAlignment(Qt.AlignCenter); self.t.setStyleSheet("font-size:20px;font-weight:bold")
        self.s = QLabel(sub); self.s.setAlignment(Qt.AlignCenter); self.s.setWordWrap(True)
        self.s.setStyleSheet("color:#9aa0a6"); self.s.setMaximumWidth(440)
        v.addStretch(); v.addWidget(self.ic); v.addWidget(self.t); v.addWidget(self.s, 0, Qt.AlignHCenter); v.addStretch()
    def set_text(self, title, sub): self.t.setText(title); self.s.setText(sub)


class DropChip(QPushButton):
    def __init__(self, name, main):
        super().__init__(name); self.pl, self.main = name, main; self.setObjectName("chip")
        self.setAcceptDrops(True); self.setCursor(Qt.PointingHandCursor); self.clicked.connect(lambda: main.open_playlist(name))
    def _drop(self, on): self.setProperty("drop", on); self.style().unpolish(self); self.style().polish(self)
    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(MIME): e.acceptProposedAction(); self._drop(True)
    def dragLeaveEvent(self, e): self._drop(False)
    def dropEvent(self, e):
        self._drop(False)
        try: t = json.loads(bytes(e.mimeData().data(MIME)).decode("utf-8"))
        except Exception: return
        self.main.add_to_playlist(self.pl, t); e.acceptProposedAction()


class DropBar(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main; main.bars.append(self)
        self.lay = QHBoxLayout(self); self.lay.setContentsMargins(0, 0, 0, 0); self.lay.setSpacing(8); self.refresh()
    def refresh(self):
        clear_layout(self.lay); names = list(self.main.prof.d["playlists"])
        hint = QLabel("Перетащите трек на плейлист:" if names else "Создайте плейлист — и сможете перетаскивать в него треки")
        hint.setStyleSheet("color:#9aa0a6;font-size:12px"); self.lay.addWidget(hint)
        for n in names[:8]: self.lay.addWidget(DropChip(n, self.main))
        self.lay.addStretch()


class Visualizer(QWidget):

    N = 32
    def __init__(self):
        super().__init__(); self.setFixedSize(330, 120); self.playing, self.lvl, self.t, self.vol = False, 0.0, 0.0, 0.6
        self.h = [0.0] * self.N; self.ph = [random.random() * 6.28 for _ in range(self.N)]
        self.fr = [1.2 + random.random() * 2.8 for _ in range(self.N)]
        self.timer = QTimer(self); self.timer.setInterval(33); self.timer.timeout.connect(self._tick)
    def set_playing(self, on):
        self.playing = on
        if not self.timer.isActive(): self.timer.start()
    def _tick(self):
        self.t += .033; self.lvl += ((1.0 if self.playing else 0.0) - self.lvl) * .08
        beat = .65 + .35 * abs(math.sin(self.t * 2.1))
        for i in range(self.N):
            base = .5 + .5 * math.sin(self.t * self.fr[i] + self.ph[i]); tilt = 1.0 - .55 * i / self.N
            v = (.12 + .88 * base * beat * tilt) * self.lvl * (.35 + .65 * self.vol)
            self.h[i] += (v - self.h[i]) * .35
        self.update()
        if not self.playing and self.lvl < .01: self.timer.stop()
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); W, H = self.width(), self.height()
        cw = W / self.N; bw = cw * .62; p.setPen(Qt.NoPen)
        for i, v in enumerate(self.h):
            hh = max(4.0, v * (H - 6)); x = i * cw + (cw - bw) / 2
            g = QLinearGradient(0, H - hh, 0, H); g.setColorAt(0, QColor(ACCENT)); g.setColorAt(1, QColor(ACCENT_DK))
            p.setBrush(g); p.drawRoundedRect(QRectF(x, H - hh, bw, hh), bw / 2, bw / 2)


def page_header(title, sub=""):

    w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 6); v.setSpacing(2)
    h = QLabel(title); h.setObjectName("h1"); v.addWidget(h)
    if sub:
        s = QLabel(sub); s.setObjectName("sub"); v.addWidget(s)
    return w

def strip_btn(text, size):
    b = QToolButton(); b.setText(text[:14]); b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
    b.setIconSize(QSize(size, size)); b.setFixedSize(size + 28, size + 36); return b


def clear_layout(lay):
    while lay.count():
        w = lay.takeAt(0).widget()
        if w: w.deleteLater()


def dur(ms):
    h, m = ms // 3600000, ms // 60000 % 60
    return f"{h} ч {m} мин" if h else f"{m} мин {ms // 1000 % 60} с"


class TrackList(QListWidget):
    play = Signal(list, int)
    def __init__(self, main):
        super().__init__(); self.main = main; self.tracks = []
        self.mode, self.stackw, self.empty, self.shim = None, None, None, 0.0
        self.skel_anim = QVariantAnimation(self); self.skel_anim.setDuration(1300); self.skel_anim.setStartValue(0.0)
        self.skel_anim.setEndValue(1.0); self.skel_anim.setLoopCount(-1); self.skel_anim.valueChanged.connect(self._sk)
        self.setDragEnabled(True); self.setItemDelegate(TrackDelegate(self)); self.setMouseTracking(True)
        self.setUniformItemSizes(True)
        self.hover_row, self.hov_k = -1, 1.0
        self.hov_anim = QVariantAnimation(self); self.hov_anim.setDuration(170)
        self.hov_anim.setStartValue(0.0); self.hov_anim.setEndValue(1.0); self.hov_anim.valueChanged.connect(self._hk)
        self.itemDoubleClicked.connect(lambda it: self.play.emit(self.tracks, self.row(it)))
        self.setContextMenuPolicy(Qt.CustomContextMenu); self.customContextMenuRequested.connect(self._menu)
    def _hk(self, v): self.hov_k = v; self.viewport().update()
    def mouseMoveEvent(self, e):
        it = self.itemAt(e.position().toPoint()); row = self.row(it) if it else -1
        if row != self.hover_row:
            self.hover_row = row; self.hov_k = 0.0; self.hov_anim.stop()
            if row >= 0: self.hov_anim.start()
        super().mouseMoveEvent(e)
    def leaveEvent(self, e):
        self.hover_row = -1; self.hov_anim.stop(); self.viewport().update(); super().leaveEvent(e)
    def set_tracks(self, tracks):
        self.skel_anim.stop(); self.clear(); self.tracks = list(tracks)
        for n, t in enumerate(self.tracks):
            it = QListWidgetItem(); it.setData(Qt.UserRole, n); self.addItem(it)
            if t["cover"]: load_pix(t["cover"], lambda p, it=it: it.setData(Qt.DecorationRole, rounded(p, 48, 8)))
        if self.stackw: self.stackw.setCurrentIndex(1 if self.tracks else 0)
    def _sk(self, v): self.shim = v; self.viewport().update()
    def skeleton(self, n=8):
        self.clear(); self.tracks = []
        for _ in range(n):
            it = QListWidgetItem(); it.setData(Qt.UserRole, -1); self.addItem(it)
        if self.stackw: self.stackw.setCurrentIndex(1)
        self.skel_anim.start()
    def wrap(self, icon, title, sub):
        self.empty = EmptyState(icon, title, sub); st = QStackedWidget()
        st.addWidget(self.empty); st.addWidget(self); st.setCurrentIndex(0); self.stackw = st; return st
    def startDrag(self, actions):
        it = self.currentItem(); n = it.data(Qt.UserRole) if it else None
        if n is None or not 0 <= n < len(self.tracks): return
        md = QMimeData(); md.setData(MIME, QByteArray(json.dumps(self.tracks[n]).encode("utf-8")))
        dr = QDrag(self); dr.setMimeData(md)
        dr.setPixmap(ico("note", "#ffffff", "#ffffff", 28).pixmap(28, 28)); dr.exec(Qt.CopyAction)
    def _menu(self, pos):
        it = self.itemAt(pos)
        if not it or not self.tracks: return
        n = it.data(Qt.UserRole)
        if n is None or not 0 <= n < len(self.tracks): return
        self.main.track_menu(self.tracks[n], self.mapToGlobal(pos), self.mode)


fmt = lambda ms: f"{ms // 60000}:{ms // 1000 % 60:02d}"

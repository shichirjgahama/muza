from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from config import ACCENT
from ui.theme import T


def circle(p, size):
    p = p.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    out = QPixmap(size, size); out.fill(Qt.transparent)
    q = QPainter(out); q.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath(); path.addEllipse(0, 0, size, size); q.setClipPath(path)
    q.drawPixmap(0, 0, p); q.end()
    return out


def draw_icon(p, name, rect, color):
    p.save(); p.translate(rect.x(), rect.y()); p.scale(rect.width() / 24, rect.height() / 24)
    c = QColor(color); pen = QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    def fill(): p.setPen(Qt.NoPen); p.setBrush(c)
    def line(): p.setPen(pen); p.setBrush(Qt.NoBrush)
    P = QPointF; fill()
    if name == "play": p.drawPolygon(QPolygonF([P(7, 4), P(20, 12), P(7, 20)]))
    elif name == "pause": p.drawRoundedRect(QRectF(6, 4, 4, 16), 1.5, 1.5); p.drawRoundedRect(QRectF(14, 4, 4, 16), 1.5, 1.5)
    elif name == "prev": p.drawRoundedRect(QRectF(5, 5, 3, 14), 1.2, 1.2); p.drawPolygon(QPolygonF([P(19, 5), P(9, 12), P(19, 19)]))
    elif name == "next": p.drawRoundedRect(QRectF(16, 5, 3, 14), 1.2, 1.2); p.drawPolygon(QPolygonF([P(5, 5), P(15, 12), P(5, 19)]))
    elif name in ("heart", "heart_fill"):
        h = QPainterPath(); h.moveTo(12, 21)
        h.cubicTo(5, 15.5, 2, 12, 2, 8.2); h.cubicTo(2, 5.2, 4.3, 3, 7.2, 3); h.cubicTo(9.2, 3, 11, 4, 12, 5.7)
        h.cubicTo(13, 4, 14.8, 3, 16.8, 3); h.cubicTo(19.7, 3, 22, 5.2, 22, 8.2); h.cubicTo(22, 12, 19, 15.5, 12, 21)
        if name == "heart": line()
        p.drawPath(h)
    elif name == "block": line(); p.drawEllipse(QRectF(3, 3, 18, 18)); p.drawLine(P(5.7, 18.3), P(18.3, 5.7))
    elif name == "wave":
        line(); w = QPainterPath(); w.moveTo(2, 12); w.cubicTo(5, 3, 8, 3, 12, 12); w.cubicTo(16, 21, 19, 21, 22, 12); p.drawPath(w)
    elif name == "search": line(); p.drawEllipse(QRectF(4, 4, 11, 11)); p.drawLine(P(13.5, 13.5), P(20, 20))
    elif name == "chart":
        for r in ((4, 12, 4, 8), (10, 5, 4, 15), (16, 9, 4, 11)): p.drawRoundedRect(QRectF(*r), 1.5, 1.5)
    elif name == "folder":
        line(); f = QPainterPath(); f.moveTo(3, 7); f.lineTo(9, 7); f.lineTo(11, 9.5); f.lineTo(21, 9.5)
        f.lineTo(21, 19); f.lineTo(3, 19); f.closeSubpath(); p.drawPath(f)
    elif name == "trophy":
        line(); t = QPainterPath(); t.moveTo(7, 4); t.lineTo(17, 4); t.lineTo(17, 9)
        t.cubicTo(17, 12, 14.5, 14, 12, 14); t.cubicTo(9.5, 14, 7, 12, 7, 9); t.closeSubpath(); p.drawPath(t)
        p.drawLine(P(12, 14), P(12, 18)); p.drawLine(P(8, 20), P(16, 20))
        p.drawLine(P(7, 6), P(4, 6)); p.drawLine(P(4, 6), P(4, 8.5)); p.drawLine(P(17, 6), P(20, 6)); p.drawLine(P(20, 6), P(20, 8.5))
    elif name == "lyrics": line(); p.drawLine(P(4, 7), P(20, 7)); p.drawLine(P(4, 12), P(20, 12)); p.drawLine(P(4, 17), P(14, 17))
    elif name == "volume":
        p.drawPolygon(QPolygonF([P(4, 9), P(8, 9), P(13, 5), P(13, 19), P(8, 15), P(4, 15)]))
        line(); a = QPainterPath(); a.moveTo(16, 9); a.cubicTo(18.5, 10.5, 18.5, 13.5, 16, 15); p.drawPath(a)
    elif name == "user":
        line(); p.drawEllipse(QRectF(8, 4, 8, 8)); u = QPainterPath(); u.moveTo(4, 20); u.cubicTo(4, 14, 20, 14, 20, 20); p.drawPath(u)
    elif name == "clock": line(); p.drawEllipse(QRectF(3, 3, 18, 18)); p.drawLine(P(12, 7), P(12, 12)); p.drawLine(P(12, 12), P(15.5, 14))
    elif name == "download":
        line(); p.drawLine(P(12, 4), P(12, 15)); p.drawLine(P(7.5, 10.5), P(12, 15)); p.drawLine(P(16.5, 10.5), P(12, 15))
        p.drawLine(P(5, 19.5), P(19, 19.5))
    elif name == "note":
        p.drawEllipse(QRectF(5, 15, 6, 5)); p.drawEllipse(QRectF(14, 13, 6, 5)); line()
        p.drawLine(P(10.5, 17), P(10.5, 6)); p.drawLine(P(19.5, 15), P(19.5, 4)); p.drawLine(P(10.5, 6), P(19.5, 4))
    elif name == "sliders":
        line()
        for y, x in ((6, 9), (12, 15), (18, 8)):
            p.drawLine(P(4, y), P(20, y)); p.setBrush(QColor(T("#121316"))); p.drawEllipse(P(x, y), 2.4, 2.4); p.setBrush(Qt.NoBrush)
    elif name == "sparkle":
        q = QPainterPath(); q.moveTo(12, 2); q.cubicTo(12.8, 8, 16, 11.2, 22, 12); q.cubicTo(16, 12.8, 12.8, 16, 12, 22)
        q.cubicTo(11.2, 16, 8, 12.8, 2, 12); q.cubicTo(8, 11.2, 11.2, 8, 12, 2); p.drawPath(q)
    elif name == "moon":
        line(); q = QPainterPath(); q.moveTo(20.5, 13.5); q.cubicTo(19, 18.5, 13, 21.5, 8, 19); q.cubicTo(3, 16.5, 2.5, 9.5, 7, 5.5)
        q.cubicTo(7.5, 5.2, 8, 5, 8.5, 4.8); q.cubicTo(6.5, 9.5, 10, 14.5, 15.5, 15.2); q.cubicTo(17.5, 15.4, 19.3, 14.8, 20.5, 13.5); p.drawPath(q)
    elif name == "more":
        for x in (5, 12, 19): p.drawEllipse(P(x, 12), 1.9, 1.9)
    elif name == "mini":
        line(); p.drawRoundedRect(QRectF(3, 5, 18, 14), 3, 3); fill(); p.drawRoundedRect(QRectF(12, 12, 7, 5), 1.5, 1.5)
    p.restore()


def ico(name, color="#9aa0a6", on=ACCENT, size=22):
    icon = QIcon()
    for c, state in ((color, QIcon.State.Off), (on, QIcon.State.On)):
        pm = QPixmap(size * 2, size * 2); pm.fill(Qt.transparent); pm.setDevicePixelRatio(2)
        q = QPainter(pm); q.setRenderHint(QPainter.Antialiasing); draw_icon(q, name, QRectF(0, 0, size, size), c); q.end()
        icon.addPixmap(pm, QIcon.Mode.Normal, state)
    return icon


def rounded(p, size, rad):
    p = p.scaled(size * 2, size * 2, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    out = QPixmap(size * 2, size * 2); out.fill(Qt.transparent); out.setDevicePixelRatio(2)
    q = QPainter(out); q.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath(); path.addRoundedRect(0, 0, size, size, rad, rad); q.setClipPath(path)
    q.drawPixmap(QRectF(0, 0, size, size), p, QRectF(p.rect())); q.end()
    return out

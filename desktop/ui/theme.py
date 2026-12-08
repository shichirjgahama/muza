from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

ACCENT = "#5E6AD2"
ACCENT_SOFT = "#20243D"

STYLESHEET = f"""
QWidget {{
    background: #101012;
    color: #E6E6E9;
    font-family: "Segoe UI", "Inter", Arial, sans-serif;
    font-size: 13px;
}}
QMainWindow {{ background: #101012; }}
QLabel {{ background: transparent; }}
QFrame#sidebar {{
    background: #141416;
    border-right: 1px solid #26262B;
}}
QFrame#topbar {{
    background: #101012;
    border-bottom: 1px solid #26262B;
}}
QLabel#appTitle {{
    font-size: 18px;
    font-weight: 700;
    color: #F5F5F7;
}}
QLabel#version {{
    font-size: 11px;
    color: #6F6F79;
}}
QLabel#sectionLabel {{
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.2px;
    color: #6F6F79;
    padding: 10px 12px 4px 12px;
}}
QLabel#pageTitle {{
    font-size: 26px;
    font-weight: 700;
    color: #F5F5F7;
}}
QLabel#pageSubtitle {{
    font-size: 13px;
    color: #8A8A95;
}}
QLabel#breadcrumb {{
    font-size: 12px;
    color: #8A8A95;
}}
QLabel#statusText {{
    color: #8A8A95;
}}
QLabel#emptyTitle {{
    font-size: 16px;
    font-weight: 700;
    color: #D9D9DE;
}}
QLabel#emptyHint {{
    color: #777782;
}}
QLabel#searchHint {{
    font-size: 11px;
    color: #777782;
}}
QLabel#fieldLabel {{
    font-size: 11px;
    font-weight: 700;
    color: #8A8A95;
}}
QLabel#cardTitle {{
    font-size: 15px;
    font-weight: 700;
    color: #F0F0F3;
}}
QLabel#cardMeta {{
    font-size: 12px;
    color: #8A8A95;
}}
QLabel#cardValue {{
    font-size: 12px;
    font-weight: 700;
    color: #9AA4FF;
}}
QLabel#cardStatusDone {{
    font-size: 12px;
    font-weight: 700;
    color: #64C88A;
}}
QLabel#cardStatusFailed {{
    font-size: 12px;
    font-weight: 700;
    color: #E06C75;
}}
QPushButton {{
    background: #1C1C20;
    color: #D7D7DC;
    border: 1px solid #2E2E34;
    border-radius: 7px;
    padding: 8px 14px;
}}
QPushButton:hover {{ background: #24242A; border-color: #3A3A43; }}
QPushButton:pressed {{ background: #17171B; }}
QPushButton:disabled {{ color: #55555E; border-color: #24242A; }}
QPushButton#navButton {{
    background: transparent;
    border: 1px solid transparent;
    border-left: 2px solid transparent;
    border-radius: 6px;
    text-align: left;
    padding: 9px 12px;
    color: #A0A0AB;
    font-size: 13px;
}}
QPushButton#navButton:hover {{ background: #1B1B1F; color: #E6E6E9; }}
QPushButton#navButton:checked {{
    background: #232329;
    border-left: 2px solid {ACCENT};
    color: #FFFFFF;
}}
QPushButton#primaryButton {{
    background: {ACCENT};
    border: 1px solid {ACCENT};
    color: #FFFFFF;
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{ background: #6E79DE; }}
QPushButton#primaryButton:pressed {{ background: #525CBA; }}
QPushButton#ghostButton {{ background: transparent; }}
QLineEdit, QSpinBox {{
    background: #17171B;
    border: 1px solid #2E2E34;
    border-radius: 8px;
    padding: 9px 12px;
    color: #ECECF0;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QSpinBox:focus {{ border-color: {ACCENT}; }}
QLineEdit#searchInput {{
    background: #17171B;
    border: 1px solid #33333A;
    border-radius: 12px;
    padding: 14px 16px;
    font-size: 15px;
}}
QCheckBox#sourceChip {{
    background: #1A1A1E;
    border: 1px solid #303038;
    border-radius: 14px;
    padding: 6px 12px;
    color: #9A9AA5;
}}
QCheckBox#sourceChip:hover {{ border-color: #47474F; }}
QCheckBox#sourceChip:checked {{
    background: {ACCENT_SOFT};
    border-color: {ACCENT};
    color: #DDE1FF;
}}
QTableWidget {{
    background: #141416;
    alternate-background-color: #171719;
    border: 1px solid #26262B;
    border-radius: 10px;
    gridline-color: transparent;
    selection-background-color: #262B45;
    selection-color: #FFFFFF;
    padding: 0px;
}}
QTableWidget::item {{
    border: none;
    border-bottom: 1px solid #232329;
    padding: 8px 10px;
}}
QTableWidget::item:hover {{ background: #1C1C21; }}
QTableWidget::item:selected {{ background: #262B45; }}
QHeaderView::section {{
    background: #141416;
    color: #75757F;
    border: none;
    border-right: none;
    border-bottom: 1px solid #2A2A30;
    padding: 10px 10px;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
}}
QTableWidget::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid #4A4A54;
    border-radius: 4px;
    background: #17171B;
}}
QTableWidget::indicator:checked {{
    background: {ACCENT};
    border: 1px solid {ACCENT};
}}
QFrame#card {{
    background: #151517;
    border: 1px solid #28282E;
    border-radius: 12px;
}}
QFrame#emptyState {{
    background: #151517;
    border: 1px dashed #33333B;
    border-radius: 14px;
}}
QFrame#downloadCard {{
    background: #151517;
    border: 1px solid #28282E;
    border-radius: 12px;
}}
QProgressBar {{
    background: #25252B;
    border: none;
    border-radius: 4px;
    height: 6px;
    text-align: center;
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}
QFrame#pageSize {{
    background: #1A1A1E;
    border: 1px solid #303038;
    border-radius: 9px;
}}
QSpinBox#pageSizeSpin {{
    background: transparent;
    border: none;
    padding: 4px 2px;
    width: 56px;
}}
QLabel#statusChipDone {{
    background: #163B2A;
    color: #6DDC9B;
    border-radius: 14px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 700;
}}
QFrame#collectionBar {{
    background: #151517;
    border: 1px solid #28282E;
    border-radius: 12px;
}}
QLabel#filterChip, QPushButton#filterChip {{
    background: #1A1A1E;
    border: 1px solid #303038;
    border-radius: 14px;
    padding: 6px 12px;
    color: #9A9AA5;
}}
QPushButton#filterChip[active="true"] {{
    background: #20243D;
    border-color: #5E6AD2;
    color: #DDE1FF;
}}
QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 9px; }}
QScrollBar::handle:vertical {{ background: #34343C; border-radius: 4px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QToolTip {{
    background: #232329;
    color: #E6E6E9;
    border: 1px solid #3A3A43;
}}
"""


def _icon(kind: str, color: str = "#9A9AA5", size: int = 20) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(1.7)
    painter.setPen(pen)
    rect = QRect(2, 2, size - 4, size - 4)

    if kind == "search":
        painter.drawEllipse(rect.adjusted(1, 1, -4, -4))
        painter.drawLine(
            QPointF(size * 0.62, size * 0.62), QPointF(size * 0.84, size * 0.84)
        )
    elif kind == "download":
        painter.drawLine(QPointF(size / 2, 3), QPointF(size / 2, size - 6))
        painter.drawLine(QPointF(size / 2 - 5, size - 11), QPointF(size / 2, size - 6))
        painter.drawLine(QPointF(size / 2 + 5, size - 11), QPointF(size / 2, size - 6))
        painter.drawLine(QPointF(3, size - 3), QPointF(size - 3, size - 3))
    elif kind == "settings":
        painter.drawEllipse(rect.adjusted(3, 3, -3, -3))
        for angle in range(0, 360, 60):
            radians = angle * 3.14159 / 180
            cx, cy = size / 2, size / 2
            inner, outer = size * 0.27, size * 0.44
            painter.drawLine(
                QPointF(cx + inner * math.cos(radians),
                        cy + inner * math.sin(radians)),
                QPointF(cx + outer * math.cos(radians),
                        cy + outer * math.sin(radians)),
            )
    elif kind == "playlist":
        for offset in (5, 10, 15):
            painter.drawLine(QPointF(4, offset), QPointF(size - 5, offset))
        painter.drawEllipse(QPointF(size - 6, size - 5), 2.5, 2.5)
        painter.drawLine(QPointF(size - 6, size - 5), QPointF(size - 6, size - 10))
    elif kind == "disc":
        painter.drawEllipse(rect)
        painter.drawEllipse(rect.adjusted(5, 5, -5, -5))
        painter.drawEllipse(
            QPointF(size / 2, size / 2), size * 0.09, size * 0.09
        )
    elif kind == "folder":
        painter.drawRect(3, 6, size - 6, size - 9)
        painter.drawLine(3, 6, 8, 6)
        painter.drawLine(8, 6, 10, 9)
    elif kind == "refresh":
        painter.drawArc(rect, 40 * 16, 280 * 16)
        painter.drawLine(QPointF(size - 4, 4), QPointF(size - 4, 10))
        painter.drawLine(QPointF(size - 4, 4), QPointF(size - 10, 4))
    else:
        painter.drawEllipse(rect)

    painter.end()
    return QIcon(pixmap)


def icon(kind: str, color: str = "#9A9AA5", size: int = 20) -> QIcon:
    return _icon(kind, color, size)

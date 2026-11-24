import re
from config import ACCENT, ACCENT_HI, ACCENT_LO, ACCENT_RGB


THEMES = {
    "Полночь": {"#121316": "#0b0d12", "#0d0e10": "#07080c", "#1a1c21": "#12151c", "#23262d": "#1a1e28",
                "#2d313a": "#242938", "#2a2d34": "#1f2432", "#1d3a52": "#17324d", "#16222e": "#101c2b",
                "#3a3e47": "#2b3142"},
    "Классика": {},
    "Светлее": {"#121316": "#1b1d23", "#0d0e10": "#15171c", "#1a1c21": "#23262e", "#23262d": "#2c303a",
                "#2d313a": "#363b47", "#2a2d34": "#353944", "#1d3a52": "#274a66", "#16222e": "#1f2f3f", "#3a3e47": "#4a4f5a"},
    "Светлая": {"#121316": "#f3f5f9", "#0d0e10": "#e8ecf3", "#1a1c21": "#ffffff", "#23262d": "#e9edf4",
                "#2d313a": "#dfe5ef", "#2a2d34": "#d4dae6", "#1d3a52": "#d5e8fb", "#16222e": "#e3f0fd",
                "#3a3e47": "#c5cddb", "#e8eaed": "#1a2030", "#fefefe": "#141a28"},
    "Pure black": {"#121316": "#000000", "#0d0e10": "#000000", "#1a1c21": "#0c0c0e", "#23262d": "#17181b",
                   "#2d313a": "#222428", "#2a2d34": "#1c1d21", "#1d3a52": "#12304a", "#16222e": "#0b1a26", "#3a3e47": "#2a2c31"},
}
THEME = {}


def T(c): return THEME.get(c, c)


STYLE = f"""
* {{ color:#e8eaed; font-size:14px; }}
QMainWindow,QDialog,QWidget {{ background:#121316; }}
QLabel,QCheckBox {{ background:transparent; }}
#side {{ background:#0d0e10; border-right:1px solid #2a2d34; }}
#bar {{ background:#1a1c21; border:1px solid #2a2d34; border-radius:26px; }}
#h1 {{ font-size:30px; font-weight:bold; }} #logo {{ font-size:22px; font-weight:bold; color:{ACCENT}; }}
QLineEdit {{ background:#23262d; border:1px solid #2a2d34; border-radius:18px; padding:9px 14px; }}
QPushButton {{ background:#23262d; border:1px solid #2a2d34; border-radius:16px; padding:8px 14px; }}
QPushButton:hover {{ background:#2d313a; }} QPushButton:disabled {{ color:#666; }}
QPushButton:checked {{ background:#1d3a52; color:{ACCENT}; }}
#nav {{ text-align:left; background:transparent; border:none; border-radius:12px; margin:1px 10px; padding:8px 14px; font-size:15px; }}
#accent {{ background:{ACCENT}; color:#06121c; font-weight:bold; border:none; padding:10px 22px; border-radius:20px; }}
#accent:hover {{ background:{ACCENT_HI}; }} #accent:pressed {{ background:{ACCENT_LO}; }}
#accent:disabled {{ background:#23262d; color:#666; }}
#ghost {{ background:transparent; border:1px solid #3a3e47; padding:10px 22px; border-radius:20px; }}
#ghost:hover {{ border-color:{ACCENT}; color:{ACCENT}; }}
#nav:hover {{ background:#1a1c21; }}
#nav:checked {{ background:#16222e; color:{ACCENT}; font-weight:bold; }}
#bar QPushButton {{ font-size:18px; padding:6px 12px; }}
QListWidget {{ background:transparent; border:0; outline:0; }}
QListWidget::item {{ padding:6px; border-radius:8px; }}
QListWidget::item:hover {{ background:#1a1c21; }} QListWidget::item:selected {{ background:#1d3a52; }}
QToolButton {{ background:transparent; border-radius:12px; }}
QToolButton:checked {{ background:#1d3a52; border:2px solid {ACCENT}; }}
QSlider::groove:horizontal {{ height:4px; background:#3a3e47; border-radius:2px; }}
QSlider::sub-page:horizontal {{ background:{ACCENT}; border-radius:2px; }}
QSlider::handle:horizontal {{ background:{ACCENT}; width:12px; margin:-5px 0; border-radius:6px; }}
QProgressBar {{ background:#23262d; border-radius:5px; max-height:10px; }}
QProgressBar::chunk {{ background:{ACCENT}; border-radius:5px; }}
#card {{ background:#1a1c21; border-radius:14px; }}
QScrollArea {{ border:0; }} QCheckBox::indicator:checked {{ background:{ACCENT}; }}
QLineEdit:focus {{ border:1px solid {ACCENT}; }}
QComboBox {{ background:#23262d; border-radius:12px; padding:6px 12px; }}
QComboBox QAbstractItemView {{ background:#1a1c21; selection-background-color:#1d3a52; border:0; outline:0; }}
QScrollBar:vertical {{ background:transparent; width:8px; margin:4px 2px; }}
QScrollBar::handle:vertical {{ background:rgba(255,255,255,0.14); border-radius:2px; min-height:40px; }}
QScrollBar::handle:vertical:hover {{ background:rgba(255,255,255,0.32); }}
QScrollBar::handle:vertical:pressed {{ background:rgba({ACCENT_RGB},0.85); }}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{ height:0; }}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{ background:transparent; }}
QScrollBar:horizontal {{ background:transparent; height:8px; margin:2px 4px; }}
QScrollBar::handle:horizontal {{ background:rgba(255,255,255,0.14); border-radius:2px; min-width:40px; }}
QScrollBar::handle:horizontal:hover {{ background:rgba(255,255,255,0.32); }}
QScrollBar::handle:horizontal:pressed {{ background:rgba({ACCENT_RGB},0.85); }}
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {{ width:0; }}
QScrollBar::add-page:horizontal,QScrollBar::sub-page:horizontal {{ background:transparent; }}
QMenu {{ background:#1a1c21; border:1px solid #2a2d34; border-radius:8px; padding:4px; }}
QMenu::item {{ padding:8px 22px; border-radius:6px; }} QMenu::item:selected {{ background:#1d3a52; }}
#toast {{ background:#1a1c21; color:#e8eaed; border:1px solid #3a3e47; border-radius:20px; padding:0 18px; font-weight:bold; }}
#mini {{ background:#1a1c21; border:1px solid #2a2d34; border-radius:22px; }}
#chip {{ background:#1a1c21; border:1px solid #2a2d34; border-radius:14px; padding:5px 14px; font-size:12px; }}
#chip:hover {{ border-color:{ACCENT}; }}
#chip[drop="true"] {{ background:#1d3a52; border:1px solid {ACCENT}; }}
#seg {{ padding:5px 14px; font-size:12px; border-radius:13px; }}
#seg:checked {{ background:{ACCENT}; color:#06121c; font-weight:bold; }}
QSlider::groove:vertical {{ width:4px; background:#3a3e47; border-radius:2px; }}
QSlider::handle:vertical {{ background:{ACCENT}; height:12px; margin:0 -5px; border-radius:6px; }}
#banner {{ background:#2a2110; border-bottom:1px solid #5a4318; }}
#section {{ color:#6b7388; font-size:11px; font-weight:bold; padding:14px 22px 4px 22px; }}
#sub {{ color:#8a93a8; font-size:13px; }}
QToolTip {{ background:#1a1c21; color:#e8eaed; border:1px solid #2a2d34; padding:6px 8px; border-radius:8px; }}
"""


def style_for(name):
    name = "Полночь" if name == "Тёмная" else name
    m = THEMES.get(name, {}); THEME.clear(); THEME.update(m)
    if not m: return STYLE
    return re.sub("|".join(map(re.escape, m)), lambda x: m[x.group(0)], STYLE)

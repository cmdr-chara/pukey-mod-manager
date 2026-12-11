"""Visual language of the launcher: palette, fonts and stylesheet."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QLabel

import os

# Bundled, freely licensed files (OFL fonts) live next to the app.
ASSETS = Path(__file__).resolve().parent / "assets"
# Artwork is generated from the user's own Digital Artbook DLC into a local cache.
ART_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "PukeyModManager" / "art_cache"

# Palette sampled from the bar's neon, the rose-framed trick cards and the gold keys.
BG_0 = "#0A0509"
BG_1 = "#140A11"
BG_SIDEBAR = "#0C060A"
TEXT = "#F7E8EF"
TEXT_DIM = "#C2A5B5"
TEXT_MUTED = "#82687A"
ACCENT = "#FF3E8E"
ACCENT_HOVER = "#FF6AA8"
ACCENT_DEEP = "#B3155A"
ROSE_FRAME = "#7A1A33"
GOLD = "#E3B96E"
SUCCESS = "#62E3A6"
WARNING = "#F2C14E"
DANGER = "#FF5A6E"

FONT_HEADING = "Amarante"
FONT_LABEL = "Oswald"
FONT_BODY = "Segoe UI"
FONT_ICON = "Segoe Fluent Icons"

# Segoe Fluent / MDL2 glyphs shipped with Windows 10/11.
ICON_ADD = "\uE710"
ICON_DELETE = "\uE74D"
ICON_FOLDER = "\uE838"
ICON_REFRESH = "\uE72C"
ICON_PLAY = "\uE768"
ICON_PIN = "\uE718"
ICON_MIN = "\uE921"
ICON_MAX = "\uE922"
ICON_RESTORE = "\uE923"
ICON_CLOSE = "\uE8BB"
ICON_SCAN = "\uE721"
ICON_SAVE = "\uE74E"
ICON_RESET = "\uE777"
ICON_PERSON = "\uE77B"
ICON_GO = "\uE8AD"
ICON_CYCLE = "\uE8EE"
ICON_GHOST = "\uE7B3"


def asset(name: str) -> str:
    return str(ART_DIR / name)


def has_art() -> bool:
    """True when the Digital Artbook artwork (with Fam's idle animation) is available."""
    return (ART_DIR / "fam_idle.webp").is_file()


def art_source() -> str:
    marker = ART_DIR / ".built"
    if not marker.is_file():
        return "none"
    return marker.read_text(encoding="utf-8").split(":", 1)[0] or "none"


def load_fonts() -> None:
    global FONT_ICON
    fonts_dir = ASSETS / "fonts"
    for ttf in ("Amarante-Regular.ttf", "Oswald.ttf"):
        path = fonts_dir / ttf
        if path.is_file():
            QFontDatabase.addApplicationFont(str(path))
    if "Segoe Fluent Icons" not in set(QFontDatabase.families()):
        FONT_ICON = "Segoe MDL2 Assets"


def font(family: str, point_size: float, weight: QFont.Weight = QFont.Weight.Normal, spacing: float = 0.0) -> QFont:
    f = QFont(family)
    f.setPointSizeF(point_size)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return f


ROLE_FONTS = {
    "Eyebrow": lambda: font(FONT_LABEL, 9.5, QFont.Weight.Medium, 3.0),
    "Title": lambda: font(FONT_HEADING, 30),
    "Lead": lambda: font(FONT_BODY, 10.5),
    "PanelTitle": lambda: font(FONT_LABEL, 11, QFont.Weight.Medium, 1.6),
    "Body": lambda: font(FONT_BODY, 10),
    "Caption": lambda: font(FONT_BODY, 9),
    "StatValue": lambda: font(FONT_LABEL, 16, QFont.Weight.Medium, 0.5),
    "StatLabel": lambda: font(FONT_LABEL, 8.5, QFont.Weight.Normal, 1.6),
    "Telemetry": lambda: font(FONT_LABEL, 14, QFont.Weight.Normal, 0.6),
    "ParamValue": lambda: font(FONT_LABEL, 11, QFont.Weight.Medium, 0.6),
    "ModName": lambda: font(FONT_LABEL, 12.5, QFont.Weight.Medium, 0.6),
    "KeyCap": lambda: font(FONT_LABEL, 9.5, QFont.Weight.Medium, 0.6),
    "SectionTitle": lambda: font(FONT_LABEL, 9.5, QFont.Weight.Medium, 2.4),
    "Disclaimer": lambda: font(FONT_LABEL, 8.5, QFont.Weight.Normal, 2.0),
    "Emphasis": lambda: font(FONT_BODY, 10),
    "Speaker": lambda: font(FONT_LABEL, 9.5, QFont.Weight.Medium, 2.4),
    "Dialogue": lambda: font(FONT_HEADING, 13),
}


def make_label(text: str = "", role: str = "Body", wrap: bool = False) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName(role)
    lbl.setFont(ROLE_FONTS.get(role, ROLE_FONTS["Body"])())
    lbl.setWordWrap(wrap)
    return lbl


def glyph_icon(glyph: str, color: str = TEXT, px: int = 16) -> QIcon:
    pm = QPixmap(px * 2, px * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    f = QFont(FONT_ICON)
    f.setPixelSize(int(px * 1.25))
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, glyph)
    p.end()
    return QIcon(pm)


def build_qss() -> str:
    return f"""
* {{ outline: none; }}
QWidget {{
    color: {TEXT};
    background: transparent;
}}
QWidget#WindowRoot {{
    background-color: {BG_0};
    border: 1px solid #2B1421;
}}
QLabel#TitleBarText {{ color: {TEXT_MUTED}; }}
QPushButton#TitleBtn, QPushButton#TitleBtnClose {{
    font-family: "{FONT_ICON}";
    font-size: 8pt;
    color: {TEXT_DIM};
    background: transparent;
    border: none;
    border-radius: 0;
    padding: 0;
    min-width: 46px; max-width: 46px;
    min-height: 34px; max-height: 34px;
}}
QPushButton#TitleBtn:hover {{ background: rgba(255,255,255,0.07); color: {TEXT}; }}
QPushButton#TitleBtn:checked {{ color: {ACCENT}; }}
QPushButton#TitleBtnClose:hover {{ background: #C42B47; color: white; }}

QWidget#Sidebar {{
    background-color: {BG_SIDEBAR};
    border-right: 1px solid #22101B;
}}
QLabel#LogoTop {{ color: {TEXT}; }}
QLabel#LogoBottom {{ color: {ACCENT}; }}

QLabel#Eyebrow {{ color: {ACCENT}; }}
QLabel#Title {{ color: {TEXT}; }}
QLabel#Lead {{ color: {TEXT_DIM}; }}
QLabel#Body {{ color: {TEXT}; }}
QLabel#Caption {{ color: {TEXT_MUTED}; }}
QLabel#PanelTitle {{ color: {TEXT}; }}
QLabel#StatValue {{ color: {TEXT}; }}
QLabel#StatLabel {{ color: {TEXT_MUTED}; }}
QLabel#Telemetry {{ color: {GOLD}; }}
QLabel#ParamValue {{ color: {GOLD}; }}
QLabel#ModName {{ color: {TEXT}; }}
QLabel#Speaker {{ color: {ACCENT}; }}
QLabel#Dialogue {{ color: {TEXT}; }}

QLabel#SectionTitle {{ color: {TEXT_DIM}; }}
QLabel#Disclaimer {{ color: {GOLD}; }}
QLabel#Emphasis {{ color: {ACCENT_HOVER}; }}
QPushButton#Text {{
    background: transparent;
    border: none;
    padding: 4px 6px;
    color: {TEXT_DIM};
}}
QPushButton#Text:hover {{ color: {TEXT}; background: transparent; }}
QPushButton#TextDanger {{
    background: transparent;
    border: none;
    padding: 4px 6px;
    color: {TEXT_MUTED};
}}
QPushButton#TextDanger:hover {{ color: {DANGER}; background: transparent; }}
QPushButton#TextDanger:disabled {{ color: rgba(255,255,255,0.12); background: transparent; }}
QFrame#Footer {{
    background-color: rgba(8, 4, 7, 0.94);
    border-top: 1px solid #22101B;
}}
QFrame#Divider {{
    background-color: rgba(255, 255, 255, 0.07);
    max-height: 1px; min-height: 1px;
}}
QFrame#VDivider {{
    background-color: rgba(255, 255, 255, 0.08);
    max-width: 1px; min-width: 1px;
}}

QLabel#KeyCap {{
    color: {TEXT};
    background-color: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-bottom: 3px solid rgba(255, 255, 255, 0.18);
    border-radius: 5px;
    padding: 1px 7px 0px 7px;
}}

QPushButton {{
    font-family: "{FONT_LABEL}";
    font-size: 10pt;
    color: {TEXT};
    background-color: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 6px;
    padding: 7px 14px;
}}
QPushButton:hover {{
    background-color: rgba(255, 255, 255, 0.10);
    border-color: rgba(255, 106, 168, 0.55);
}}
QPushButton:pressed {{ background-color: rgba(255, 255, 255, 0.04); }}
QPushButton:disabled {{
    color: {TEXT_MUTED};
    border-color: rgba(255,255,255,0.05);
    background-color: rgba(255,255,255,0.02);
}}
QPushButton#Primary {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 {ACCENT_DEEP});
    border: 1px solid #FF7DB3;
    color: white;
}}
QPushButton#Primary:hover {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT_HOVER}, stop:1 {ACCENT});
}}
QPushButton#Danger {{
    background: transparent;
    border: 1px solid rgba(255, 90, 110, 0.32);
    color: {DANGER};
}}
QPushButton#Danger:hover {{ background-color: rgba(255, 90, 110, 0.12); border-color: {DANGER}; }}
QPushButton#Segment {{
    background: transparent;
    border: none;
    border-radius: 6px;
    color: {TEXT_DIM};
    padding: 6px 14px;
}}
QPushButton#Segment:hover {{ color: {TEXT}; background-color: rgba(255,255,255,0.05); }}
QPushButton#Segment:checked {{ color: white; background-color: rgba(255, 62, 142, 0.85); }}
QFrame#SegmentGroup {{
    background-color: rgba(0, 0, 0, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 8px;
}}
QPushButton#PlayButton {{
    font-family: "{FONT_LABEL}";
    font-size: 16pt;
    font-weight: 600;
    color: white;
    border: 1px solid #FF8DBD;
    border-radius: 8px;
    padding: 9px 30px;
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FF4B97, stop:0.55 #E0226F, stop:1 #9C0E48);
}}
QPushButton#PlayButton:hover {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FF77B1, stop:0.55 #F23C84, stop:1 #B4155A);
}}
QPushButton#PlayButton:disabled {{
    color: {SUCCESS};
    border-color: rgba(98, 227, 166, 0.5);
    background-color: rgba(98, 227, 166, 0.10);
}}

QSlider {{ min-height: 20px; }}
QSlider::groove:horizontal {{
    height: 4px;
    background: rgba(255, 255, 255, 0.10);
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT_DEEP}, stop:1 {ACCENT});
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: white;
    border: 3px solid {ACCENT};
    width: 10px; height: 10px;
    margin: -7px 0;
    border-radius: 8px;
}}
QSlider::handle:horizontal:hover {{ border-color: {ACCENT_HOVER}; }}

QLineEdit {{
    background-color: rgba(0, 0, 0, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 6px;
    padding: 6px 9px;
    color: {TEXT};
    selection-background-color: {ACCENT_DEEP};
}}
QLineEdit:focus {{ border-color: {ACCENT}; }}
QPlainTextEdit {{
    background-color: rgba(4, 2, 4, 0.86);
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 8px;
    padding: 10px;
    color: #E6CCD9;
    font-family: "Cascadia Mono", "Consolas";
    font-size: 9.5pt;
    selection-background-color: {ACCENT_DEEP};
}}

QTableWidget {{
    background-color: transparent;
    alternate-background-color: rgba(255, 255, 255, 0.025);
    border: none;
    gridline-color: transparent;
    selection-background-color: rgba(255, 62, 142, 0.22);
    selection-color: {TEXT};
}}
QTableWidget::item {{ padding: 0 8px; border-bottom: 1px solid rgba(255,255,255,0.04); }}
QHeaderView::section {{
    background-color: transparent;
    color: {TEXT_MUTED};
    font-family: "{FONT_LABEL}";
    font-size: 8.5pt;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid rgba(255, 80, 150, 0.22);
}}
QTableCornerButton::section {{ background: transparent; border: none; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: rgba(255, 255, 255, 0.14); border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: rgba(255, 106, 168, 0.6); }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ height: 0; background: none; }}
QScrollBar:horizontal {{ height: 0; }}

QToolTip {{
    background-color: #1A0C15;
    color: {TEXT};
    border: 1px solid {ROSE_FRAME};
    padding: 6px 8px;
}}
QMessageBox, QInputDialog, QFileDialog {{ background-color: {BG_1}; }}
"""

"""Visual tokens for ModelDock's dark desktop theme."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont

BG = "#080E1B"
SURFACE = "#10192A"
SURFACE_RAISED = "#131F33"
SURFACE_SOFT = "#0C1525"
BORDER = "#202D43"
BORDER_SOFT = "#1A263A"
TEXT = "#F1F5F9"
TEXT_SOFT = "#B7C4D8"
TEXT_MUTED = "#8294AE"
TEXT_DIM = "#5F718C"
SUCCESS = "#34D399"
WARNING = "#FBBF24"
DANGER = "#FB7185"
INFO = "#60A5FA"
ACCENT = "#2DD4BF"


def rgba(color: str, alpha: int) -> str:
    c = QColor(color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha})"


APP_QSS = f"""
* {{
    font-family: "Microsoft YaHei UI", "Segoe UI";
    font-size: 14px;
    color: {TEXT};
    outline: none;
}}
QMainWindow, QDialog {{
    background-color: {BG};
}}
QWidget#root {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #09101E, stop:0.50 #0B1322, stop:1 #0A1220);
}}
QLabel {{
    background: transparent;
}}
QLabel#appTitle {{
    font-family: "Segoe UI", "Microsoft YaHei UI";
    font-size: 27px;
    font-weight: 700;
    letter-spacing: -0.4px;
    color: #F8FAFC;
}}
QLabel#appTag {{
    font-size: 13px;
    font-weight: 600;
    color: #5EEAD4;
    background-color: rgba(45, 212, 191, 20);
    border: 1px solid rgba(45, 212, 191, 56);
    border-radius: 10px;
    padding: 3px 10px;
}}
QLabel#appSubtitle {{
    font-size: 13px;
    color: {TEXT_MUTED};
}}
QLabel#sectionTiny {{
    color: {TEXT_DIM};
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1px;
}}
QFrame#enginePill {{
    background-color: rgba(16, 25, 42, 220);
    border: 1px solid {BORDER};
    border-radius: 18px;
}}
QLabel#engineText {{
    color: {TEXT_SOFT};
    font-size: 13px;
    font-weight: 600;
}}
QLabel#engineCount {{
    color: {TEXT};
    font-size: 13px;
    font-weight: 700;
}}
QFrame#resourcePanel {{
    background-color: rgba(16, 25, 42, 235);
    border: 1px solid {BORDER};
    border-radius: 20px;
}}
QLabel#sectionEyebrow {{
    color: {TEXT_MUTED};
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.5px;
}}
QLabel#resourceLive {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}
QFrame#modelCard {{
    border-radius: 22px;
}}
QLabel#cardTitle {{
    font-family: "Segoe UI", "Microsoft YaHei UI";
    font-size: 24px;
    font-weight: 700;
    color: #F8FAFC;
}}
QLabel#cardSubtitle {{
    font-size: 13px;
    font-weight: 600;
}}
QLabel#cardDescription {{
    color: {TEXT_SOFT};
    font-size: 14px;
    line-height: 22px;
}}
QFrame#metricTile {{
    background-color: rgba(9, 16, 30, 150);
    border: 1px solid {BORDER_SOFT};
    border-radius: 12px;
}}
QLabel#metricCaption {{
    color: {TEXT_MUTED};
    font-size: 11px;
    font-weight: 500;
}}
QLabel#metricValue {{
    color: #E8EEF8;
    font-family: "Segoe UI", "Microsoft YaHei UI";
    font-size: 15px;
    font-weight: 650;
}}
QLabel#runtimeText {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}
QLabel#statusHint {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}
QPushButton#primaryButton, QPushButton#dangerButton {{
    min-height: 46px;
    border-radius: 12px;
    font-size: 14px;
    font-weight: 700;
    padding: 0 16px;
}}
QPushButton#ghostButton {{
    min-height: 28px;
    padding: 0 8px;
    border: none;
    border-radius: 8px;
    background: transparent;
    color: {TEXT_MUTED};
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#ghostButton:hover {{
    color: #E2E8F0;
    background-color: rgba(148, 163, 184, 24);
}}
QPushButton#ghostButton:pressed {{
    background-color: rgba(148, 163, 184, 40);
}}
QPushButton#ghostButton:disabled {{
    color: #46566E;
    background: transparent;
}}
QPushButton#stopAllButton {{
    min-height: 38px;
    border-radius: 11px;
    padding: 0 15px;
    color: #FFB3BF;
    background-color: rgba(251, 113, 133, 16);
    border: 1px solid rgba(251, 113, 133, 62);
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#stopAllButton:hover {{
    background-color: rgba(251, 113, 133, 32);
    border-color: rgba(251, 113, 133, 110);
    color: #FFD0D7;
}}
QPushButton#stopAllButton:pressed {{
    background-color: rgba(251, 113, 133, 48);
}}
QPushButton#stopAllButton:disabled {{
    background-color: rgba(30, 41, 59, 130);
    border: 1px solid #223149;
    color: #50627B;
}}
QLabel#footerHint {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}
QLabel#lastUpdate {{
    color: {TEXT_DIM};
    font-size: 12px;
}}
QDialog#messageDialog, QDialog#logDialog {{
    background-color: #0E1829;
    border: 1px solid {BORDER};
    border-radius: 18px;
}}
QLabel#dialogTitle {{
    color: #F8FAFC;
    font-size: 20px;
    font-weight: 700;
}}
QLabel#dialogBody {{
    color: {TEXT_SOFT};
    font-size: 14px;
    line-height: 23px;
}}
QLabel#dialogPath {{
    color: {TEXT_DIM};
    font-size: 11px;
}}
QPushButton#dialogPrimary, QPushButton#dialogDanger, QPushButton#dialogSecondary {{
    min-height: 40px;
    border-radius: 10px;
    padding: 0 18px;
    font-size: 13px;
    font-weight: 650;
}}
QPushButton#dialogPrimary {{
    background-color: #2DD4BF;
    color: #052A28;
    border: none;
}}
QPushButton#dialogPrimary:hover {{ background-color: #5EEAD4; }}
QPushButton#dialogDanger {{
    background-color: rgba(251, 113, 133, 28);
    color: #FFC1CA;
    border: 1px solid rgba(251, 113, 133, 100);
}}
QPushButton#dialogDanger:hover {{ background-color: rgba(251, 113, 133, 50); }}
QPushButton#dialogSecondary {{
    background-color: #16243A;
    color: {TEXT_SOFT};
    border: 1px solid #2A3B55;
}}
QPushButton#dialogSecondary:hover {{ background-color: #1C2D47; color: #F1F5F9; }}
QPlainTextEdit#logView {{
    background-color: #080F1D;
    color: #BCCBE0;
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 12px;
    font-family: "Cascadia Mono", "Consolas";
    font-size: 12px;
    selection-background-color: #1F6F78;
    selection-color: white;
}}
QFrame#logTabs {{
    background-color: #0A1322;
    border: 1px solid {BORDER};
    border-radius: 11px;
}}
QPushButton#logTab {{
    border: none;
    border-radius: 8px;
    min-height: 32px;
    padding: 0 14px;
    color: {TEXT_MUTED};
    background: transparent;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#logTab:hover {{ color: #E2E8F0; }}
QPushButton#logTab:checked {{
    color: #F8FAFC;
    background-color: #1B2B44;
}}
QScrollBar:vertical {{
    width: 10px;
    margin: 2px;
    background: transparent;
}}
QScrollBar::handle:vertical {{
    min-height: 28px;
    border-radius: 4px;
    background-color: #2D405A;
}}
QScrollBar::handle:vertical:hover {{ background-color: #405A7A; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QMessageBox {{
    background-color: #0E1829;
}}
QMessageBox QLabel {{
    color: {TEXT};
    font-size: 14px;
}}
"""

# v1.1 portable/configuration UI.  Kept as a second block so model cards can
# keep their per-card accent styles while dialogs share one native Qt theme.
APP_QSS += f"""
QPushButton#primaryButton {{
    background-color: {ACCENT};
    color: #052A28;
    border: 1px solid rgba(255, 255, 255, 22);
}}
QPushButton#primaryButton:hover {{ background-color: #5EEAD4; }}
QPushButton#primaryButton:pressed {{ background-color: #14B8A6; }}
QPushButton#primaryButton:disabled {{
    background-color: #162238;
    color: #51637D;
    border: 1px solid #223149;
}}
QPushButton#secondaryButton {{
    min-height: 38px;
    border-radius: 10px;
    padding: 0 15px;
    color: {TEXT_SOFT};
    background-color: #16243A;
    border: 1px solid #2A3B55;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#secondaryButton:hover {{ background-color: #1C2D47; color: #F1F5F9; }}
QPushButton#secondaryButton:pressed {{ background-color: #122037; }}
QPushButton#secondaryButton:disabled {{ color: #50627B; background-color: #121D30; border-color: #1E2D44; }}
QLineEdit, QSpinBox, QComboBox {{
    background-color: #0A1322;
    color: #E8EEF8;
    border: 1px solid #26364F;
    border-radius: 9px;
    padding: 8px 10px;
    min-height: 22px;
    selection-background-color: #1F6F78;
    selection-color: white;
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid #2DD4BF; background-color: #0B1728; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: #50627B; background-color: #0D1626; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background-color: #101B2D;
    color: #E8EEF8;
    border: 1px solid #2A3B55;
    selection-background-color: #1B2B44;
    outline: none;
}}
QLabel#dialogSubtitle {{ color: {TEXT_MUTED}; font-size: 13px; }}
QLabel#fieldLabel {{ color: {TEXT_SOFT}; font-size: 13px; font-weight: 600; padding-top: 8px; }}
QLabel#hintLabel {{ color: {TEXT_MUTED}; font-size: 12px; }}
QLabel#formError {{
    color: #FFC1CA;
    background-color: rgba(251, 113, 133, 24);
    border: 1px solid rgba(251, 113, 133, 70);
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 12px;
}}
QLabel#logPath {{ color: {TEXT_DIM}; font-size: 12px; }}
QLabel#autoLabel {{ color: #6FDDBD; font-size: 12px; font-weight: 600; }}
QPlainTextEdit#logViewer {{
    background-color: #080F1D;
    color: #BCCBE0;
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 12px;
    font-family: "Cascadia Mono", "Consolas";
    font-size: 12px;
    selection-background-color: #1F6F78;
    selection-color: white;
}}
QPlainTextEdit#logViewer QScrollBar:horizontal {{ height: 10px; margin: 2px; background: transparent; }}
QScrollBar::handle:horizontal {{ min-width: 28px; border-radius: 4px; background-color: #2D405A; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}
QScrollArea#modelScroll {{ background: transparent; border: none; }}
QWidget#cardsContainer {{ background: transparent; }}
QFrame#emptyPanel {{
    background-color: rgba(16, 25, 42, 170);
    border: 1px solid {BORDER};
    border-radius: 22px;
}}
QLabel#emptyTitle {{ color: #F8FAFC; font-size: 23px; font-weight: 700; }}
QLabel#emptyBody {{ color: {TEXT_MUTED}; font-size: 14px; }}
QLabel#addModelButtonText {{ color: #052A28; font-size: 14px; font-weight: 700; }}
QPushButton#addButton {{
    min-height: 40px;
    border-radius: 11px;
    padding: 0 16px;
    background-color: rgba(45, 212, 191, 16);
    color: #6EE7E0;
    border: 1px solid rgba(45, 212, 191, 64);
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#addButton:hover {{ background-color: rgba(45, 212, 191, 30); border-color: rgba(45, 212, 191, 120); }}
QPushButton#addButton:pressed {{ background-color: rgba(45, 212, 191, 46); }}
QPushButton#addButton:disabled {{ color: #456279; border-color: #223149; background-color: rgba(30, 41, 59, 100); }}
"""


def icon_path() -> Path:
    return runtime_assets_dir() / "app.ico"


def runtime_assets_dir() -> Path:
    from .backend import runtime_root

    return runtime_root() / "assets"


def app_stylesheet() -> str:
    """Return the complete dark theme used by the main window and its dialogs."""
    return APP_QSS


def make_app_font() -> QFont:
    """Use an installed CJK UI font with graceful fallbacks on other systems."""
    font = QFont("Microsoft YaHei UI", 10)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    return font

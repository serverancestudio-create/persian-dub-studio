"""Design tokens + Qt stylesheet for the Persian Dub Studio desktop UI."""

from __future__ import annotations

BG = "#060c14"
BG_SOFT = "#0a1320"
PANEL = "#101d2d"
PANEL_HI = "#16273b"
INPUT = "#0a1420"
BORDER = "rgba(255,255,255,0.09)"
BORDER_STRONG = "rgba(255,255,255,0.16)"
GOLD = "#e3b65a"
GOLD_HI = "#f6d58a"
GOLD_SOFT = "rgba(227,182,90,0.14)"
GOLD_BORDER = "rgba(227,182,90,0.45)"
TEAL = "#3dd6c4"
TEAL_SOFT = "rgba(61,214,196,0.14)"
VIOLET = "#8b7bff"
TEXT = "#f3f6fb"
TEXT_DIM = "#a8b6c9"
TEXT_MUTED = "#6e8098"
SUCCESS = "#3ddc97"
DANGER = "#ff6470"
WARNING = "#f5c76e"

FONT_FAMILY = '"Vazirmatn", "Noto Kufi Arabic", "Segoe UI", "Tahoma", "DejaVu Sans", sans-serif'
MONO_FAMILY = '"JetBrains Mono", "Cascadia Mono", "DejaVu Sans Mono", monospace'

LOG_COLORS = {"info": TEXT_DIM, "success": SUCCESS, "warning": WARNING, "error": DANGER}

STYLESHEET = f"""
* {{ outline: none; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget {{ color: {TEXT}; font-family: {FONT_FAMILY}; font-size: 13px; background: transparent; }}
QToolTip {{ background: {PANEL_HI}; color: {TEXT}; border: 1px solid {BORDER_STRONG}; padding: 6px 8px; border-radius: 6px; }}
QLabel#kicker {{ color: {TEAL}; font-size: 10px; font-weight: 700; letter-spacing: 1.6px; }}
QLabel#brandTitle {{ font-size: 19px; font-weight: 800; color: {TEXT}; }}
QLabel#brandSub {{ color: {TEXT_MUTED}; font-size: 11px; }}
QLabel#sectionTitle {{ font-size: 14px; font-weight: 800; color: {TEXT}; }}
QLabel#sectionHint {{ color: {TEXT_MUTED}; font-size: 11px; }}
QLabel#muted {{ color: {TEXT_MUTED}; font-size: 11px; }}
QLabel#dim {{ color: {TEXT_DIM}; font-size: 12px; }}
QLabel#heroTitle {{ font-size: 22px; font-weight: 800; color: {TEXT}; }}
QLabel#heroSub {{ font-size: 12px; color: {TEXT_DIM}; }}
QLabel#fileName {{ font-size: 15px; font-weight: 700; color: {TEXT}; }}
QLabel#fileMeta {{ font-size: 11px; color: {TEXT_DIM}; }}
QLabel#pillGold {{ background: {GOLD_SOFT}; color: {GOLD_HI}; border: 1px solid {GOLD_BORDER}; border-radius: 10px; padding: 3px 10px; font-size: 10px; font-weight: 700; }}
QLabel#pillTeal {{ background: {TEAL_SOFT}; color: {TEAL}; border: 1px solid rgba(61,214,196,0.38); border-radius: 10px; padding: 3px 10px; font-size: 10px; font-weight: 700; }}
QLabel#pillOffline {{ background: rgba(61,220,151,0.12); color: {SUCCESS}; border: 1px solid rgba(61,220,151,0.38); border-radius: 10px; padding: 3px 10px; font-size: 10px; font-weight: 700; }}
QLabel#pillDanger {{ background: rgba(255,100,112,0.12); color: {DANGER}; border: 1px solid rgba(255,100,112,0.40); border-radius: 10px; padding: 3px 10px; font-size: 10px; font-weight: 700; }}
QFrame#card {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(22,39,59,0.92), stop:1 rgba(12,23,37,0.94)); border: 1px solid {BORDER}; border-radius: 18px; }}
QFrame#cardFlat {{ background: rgba(255,255,255,0.025); border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#headerBar {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(16,29,45,0.95), stop:1 rgba(7,16,27,0.95)); border-bottom: 1px solid {BORDER}; }}
QFrame#sidebar {{ background: rgba(9,19,32,0.72); border: 1px solid {BORDER}; border-radius: 18px; }}
QFrame#dropZone {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(227,182,90,0.05), stop:1 rgba(61,214,196,0.05)); border: 1.5px dashed rgba(227,182,90,0.35); border-radius: 16px; }}
QFrame#dropZoneActive {{ background: rgba(227,182,90,0.13); border: 1.5px dashed {GOLD}; border-radius: 16px; }}
QFrame#divider {{ background: {BORDER}; max-height: 1px; min-height: 1px; border: none; }}
QPushButton {{ background: rgba(255,255,255,0.045); color: {TEXT}; border: 1px solid {BORDER}; border-radius: 11px; padding: 8px 16px; font-weight: 700; font-size: 12px; }}
QPushButton:hover {{ background: rgba(255,255,255,0.08); border-color: {GOLD_BORDER}; color: {GOLD_HI}; }}
QPushButton:pressed {{ background: {GOLD_SOFT}; }}
QPushButton:disabled {{ color: #4a5a70; background: {INPUT}; border-color: rgba(255,255,255,0.05); }}
QPushButton#primary {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {GOLD}, stop:1 {GOLD_HI}); color: #1a1305; border: 1px solid {GOLD_HI}; font-size: 14px; font-weight: 900; padding: 12px 22px; border-radius: 13px; }}
QPushButton#primary:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {GOLD_HI}, stop:1 #ffe9b0); color: #120d03; }}
QPushButton#primary:disabled {{ background: {PANEL_HI}; color: {TEXT_MUTED}; border-color: {BORDER}; }}
QPushButton#danger {{ background: rgba(255,100,112,0.12); border: 1px solid rgba(255,100,112,0.45); color: {DANGER}; }}
QPushButton#danger:hover {{ background: rgba(255,100,112,0.22); color: #ffd7da; }}
QPushButton#ghost {{ background: transparent; border: 1px solid transparent; color: {TEXT_DIM}; padding: 6px 10px; }}
QPushButton#ghost:hover {{ color: {GOLD_HI}; background: rgba(255,255,255,0.05); }}
QPushButton#seg {{ border-radius: 10px; padding: 8px 12px; background: {INPUT}; border: 1px solid {BORDER}; color: {TEXT_DIM}; }}
QPushButton#seg:checked {{ background: {GOLD_SOFT}; border: 1px solid {GOLD}; color: {GOLD_HI}; font-weight: 800; }}
QPushButton#seg:hover {{ border-color: {GOLD_BORDER}; }}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {{ background: {INPUT}; border: 1px solid {BORDER}; border-radius: 9px; padding: 7px 10px; color: {TEXT}; selection-background-color: {GOLD}; selection-color: #10131a; }}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QLineEdit:hover {{ border-color: {GOLD_BORDER}; }}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus {{ border-color: {GOLD}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {PANEL_HI}; border: 1px solid {BORDER_STRONG}; selection-background-color: {GOLD_SOFT}; selection-color: {GOLD_HI}; padding: 4px; }}
QCheckBox {{ color: {TEXT_DIM}; spacing: 8px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {BORDER_STRONG}; background: {INPUT}; }}
QCheckBox::indicator:checked {{ background: {GOLD}; border-color: {GOLD_HI}; }}
QSlider::groove:horizontal {{ height: 4px; background: rgba(255,255,255,0.10); border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {GOLD}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {GOLD_HI}; width: 14px; height: 14px; margin: -6px 0; border-radius: 7px; }}
QProgressBar {{ background: {INPUT}; border: 1px solid {BORDER}; border-radius: 8px; height: 14px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ border-radius: 7px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {TEAL}, stop:0.5 {GOLD}, stop:1 {GOLD_HI}); }}
QPlainTextEdit#logConsole {{ background: rgba(4,10,18,0.85); border: 1px solid {BORDER}; border-radius: 12px; padding: 8px; font-family: {MONO_FAMILY}; font-size: 11px; color: {TEXT_DIM}; selection-background-color: {GOLD_SOFT}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: rgba(255,255,255,0.14); border-radius: 4px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: {GOLD_BORDER}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: rgba(255,255,255,0.14); border-radius: 4px; min-width: 28px; }}
QTableWidget {{ background: {INPUT}; border: 1px solid {BORDER}; border-radius: 10px; gridline-color: rgba(255,255,255,0.06); color: {TEXT_DIM}; font-size: 11px; }}
QHeaderView::section {{ background: {PANEL_HI}; color: {TEXT_DIM}; border: none; padding: 6px; font-size: 11px; font-weight: 700; }}
"""

"""Application entry point: fonts, RTL, theme and main window."""

from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase, QPalette, QColor
from PySide6.QtWidgets import QApplication

from persian_dub_studio import __app_name__, __edition__, __version__
from persian_dub_studio.ui import styles
from persian_dub_studio.ui.main_window import MainWindow


def _pick_font() -> str:
    families = set(QFontDatabase.families())
    for name in ("Vazirmatn", "Noto Kufi Arabic", "Noto Sans Arabic", "Segoe UI", "Tahoma", "DejaVu Sans"):
        if name in families:
            return name
    return QApplication.font().family()


def create_app(argv: Optional[list] = None) -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationDisplayName(f"{__app_name__} {__version__} — {__edition__}")
    app.setStyle("Fusion")
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    font = QFont(_pick_font())
    font.setPointSize(10)
    app.setFont(font)

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(styles.BG))
    palette.setColor(QPalette.ColorRole.Base, QColor(styles.INPUT))
    palette.setColor(QPalette.ColorRole.Text, QColor(styles.TEXT))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(styles.TEXT))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(styles.TEXT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(styles.GOLD))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#10131a"))
    app.setPalette(palette)
    app.setStyleSheet(styles.STYLESHEET)
    return app


def run_app() -> int:
    app = create_app()
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(run_app())

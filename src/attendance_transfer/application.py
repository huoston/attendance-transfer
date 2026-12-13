"""Application entrypoint; no network or academic-data persistence."""

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPalette, QColor
from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow
from . import __version__


def create_app():
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("Attendance Transfer")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("AttendanceTransfer")
    app.setStyle("Fusion")
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#f3f5f8"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#14243b"))
    palette.setColor(QPalette.ColorRole.Base, QColor("white"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#14243b"))
    palette.setColor(QPalette.ColorRole.Button, QColor("white"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#14243b"))
    for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
        palette.setColor(group, QPalette.ColorRole.Highlight, QColor("#215B96"))
        palette.setColor(group, QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    app.setPalette(palette)
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "resources" / "icon.svg")))
    return app


def main():
    app = create_app()
    if "--synthetic-smoke" in sys.argv:
        from .smoke import run_smoke
        position = sys.argv.index("--synthetic-smoke")
        if position + 1 >= len(sys.argv):
            return 2
        return run_smoke(app, Path(sys.argv[position + 1]))
    window = MainWindow()
    window.show()
    return app.exec()

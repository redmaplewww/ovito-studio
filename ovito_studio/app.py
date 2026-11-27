"""Application entry point."""
from __future__ import annotations

import sys

from PySide6 import QtWidgets


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--smoke":
        from .smoke import run

        return run(sys.argv[2:])

    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("OVITO Studio")
    app.setApplicationDisplayName("OVITO Studio")
    app.setOrganizationName("ovito-studio")

    from .ui.theme import apply_theme
    apply_theme(app, "light")

    from .ui.main_window import MainWindow
    win = MainWindow()
    win.show()
    app.processEvents()
    if len(sys.argv) > 1:
        win.load_paths(sys.argv[1:])
    return app.exec()
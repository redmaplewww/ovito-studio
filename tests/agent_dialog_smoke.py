"""GUI smoke test: the assistant is a right-side dock with the new chat UI."""
import os
import sys

import ovito_studio  # noqa: F401 — preload stdlib modules before importing OVITO
from PySide6 import QtWidgets

from ovito_studio.ui.main_window import MainWindow


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window = MainWindow()
    window.load_path(os.path.abspath("testdata/fcc_traj.dump"))
    window.show()
    app.processEvents()

    panel = window.agent_panel
    assert window.agent_dock.widget() is panel
    assert not panel.service.running, "building the dock must not start Node or call an API"
    assert panel.header.title.text() == "AI Assistant"
    assert panel.header.status.text.text()
    assert panel.composer.input.placeholderText()
    assert panel.composer.btn_send.text() == "↑"
    assert panel.flow.welcome.isVisible()
    assert len(panel.flow.welcome.PROMPTS) == 4
    assert "Display:" in panel.context.label.text()

    window.open_agent()
    app.processEvents()
    assert window.agent_dock.isVisible()
    assert window.act_agent.isChecked()

    # Theme switch must re-colour the panel without errors.
    light_bg = panel.palette_map["panel_bg"]
    window.set_theme("dark")
    app.processEvents()
    assert panel.palette_map["panel_bg"] != light_bg
    assert panel.composer._palette is panel.palette_map
    window.set_theme("light")

    # Header close hides the dock and unchecks the toolbar action.
    panel.close_requested.emit()
    app.processEvents()
    assert not window.agent_dock.isVisible()
    assert not window.act_agent.isChecked()

    window.close()
    app.quit()
    print("PASS: docked assistant builds, themes switch, and no worker auto-starts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
"""Drive the real dialog end-to-end: GUI -> worker -> model -> tool -> transcript.

Requires ``twin`` unlocked; performs one real model turn with a read-only tool.
"""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-test-"))

import ovito_studio  # noqa: F401
from PySide6 import QtCore, QtWidgets

from ovito_studio.ui.agent_dialog import SETTINGS
from ovito_studio.ui.main_window import MainWindow


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window = MainWindow()
    window.load_path(os.path.abspath("testdata/fcc_traj.dump"))
    window.load_path(os.path.abspath("testdata/fcc108.xyz"))
    window.show()
    app.processEvents()

    SETTINGS.setValue("consent_given", "true")
    window.open_agent()
    app.processEvents()
    panel = window.agent_panel

    panel.composer.input.setPlainText(
        "Use the get_scene_summary tool and answer in one short sentence: how many pipelines are loaded?")
    panel._send()

    loop = QtCore.QEventLoop()
    deadline = QtCore.QElapsedTimer()
    deadline.start()

    def poll():
        text = panel.flow.conversation_text()
        if "get_scene_summary" in text and not panel._streaming and "Two" in text:
            loop.quit()
        elif deadline.elapsed() > 240_000:
            loop.quit()

    timer = QtCore.QTimer()
    timer.timeout.connect(poll)
    timer.start(400)
    loop.exec()
    timer.stop()
    app.processEvents()

    text = panel.flow.conversation_text()
    lowered = text.lower()
    ok = ("2" in text or "two" in lowered) and panel._status_state != "error"
    print(f"status={panel.header.status.text.text()!r}")
    print(f"conversation={text[-500:]!r}")
    print("PASS: docked panel completed a real model turn with a host tool"
          if ok else "FAIL: docked live turn did not complete as expected")
    window.close()
    app.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
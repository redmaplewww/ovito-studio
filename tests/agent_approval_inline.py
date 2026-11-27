"""Real model mutation approved through the inline card (no modal dialog)."""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-approval-"))

import ovito_studio  # noqa: F401
from PySide6 import QtCore, QtWidgets

from ovito_studio.ui.agent_components import ApprovalCard
from ovito_studio.ui.agent_dialog import SETTINGS
from ovito_studio.ui.main_window import MainWindow


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window = MainWindow()
    window.load_path(os.path.abspath("testdata/fcc108.xyz"))
    window.show()
    window.open_agent()
    app.processEvents()
    panel = window.agent_panel
    SETTINGS.setValue("consent_given", "true")

    panel.composer.input.setPlainText(
        "给当前管线添加一个 SliceModifier，然后告诉我修改器数量。")
    panel._send()

    state = {"card": None, "clicked": False}
    loop = QtCore.QEventLoop()
    deadline = QtCore.QElapsedTimer()
    deadline.start()

    def poll():
        if state["card"] is None:
            for item in panel.flow._items:
                if isinstance(item, ApprovalCard):
                    state["card"] = item
                    item.allow.click()
                    state["clicked"] = True
                    break
        if state["clicked"] and state["card"] is not None and not panel._streaming:
            loop.quit()
        elif deadline.elapsed() > 300_000:
            loop.quit()

    timer = QtCore.QTimer()
    timer.timeout.connect(poll)
    timer.start(200)
    loop.exec()
    timer.stop()
    app.processEvents()

    modifiers = len(window.session.current.modifiers)
    card = state["card"]
    ok = (state["clicked"] and card is not None and modifiers == 1
          and "已允许" in card.status.text() and panel._status_state != "error")
    print(f"clicked={state['clicked']} modifiers={modifiers} card={card.status.text() if card else None}")
    print(f"status={panel.header.status.text.text()!r}")
    print(f"conversation={panel.flow.conversation_text()[-400:]!r}")
    print("PASS: inline approval allowed the mutation without a modal dialog"
          if ok else "FAIL: inline approval flow did not complete")
    window.close()
    app.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
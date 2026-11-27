"""UI session switching: new session, reopen JSONL, replay cards, keep context."""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-switch-"))

import ovito_studio  # noqa: F401
from PySide6 import QtCore, QtWidgets

from ovito_studio.ui.agent_dialog import SETTINGS
from ovito_studio.ui.main_window import MainWindow


def wait_until(predicate, timeout_ms: int = 300_000) -> bool:
    loop = QtCore.QEventLoop()
    deadline = QtCore.QElapsedTimer()
    deadline.start()

    def poll():
        if predicate() or deadline.elapsed() > timeout_ms:
            loop.quit()

    timer = QtCore.QTimer()
    timer.timeout.connect(poll)
    timer.start(250)
    loop.exec()
    timer.stop()
    return predicate()


def send_and_wait(panel, text: str) -> bool:
    panel.composer.input.setPlainText(text)
    panel._send()
    return wait_until(lambda: not panel._streaming and bool(panel.flow._items))


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window = MainWindow()
    window.load_path(os.path.abspath("testdata/fcc_traj.dump"))
    window.show()
    window.open_agent()
    app.processEvents()
    panel = window.agent_panel
    SETTINGS.setValue("consent_given", "true")

    if not send_and_wait(panel, "Remember the number 7 for later. Reply with OK only."):
        print("FAIL: first turn did not finish")
        return 1
    path = panel.service.session_path
    if not path or not os.path.isfile(path):
        print(f"FAIL: no persisted session file ({path})")
        return 1

    panel._new_session()
    assert not panel.flow._items and panel.flow.welcome.isVisible()
    assert not panel.service.session_path

    panel._open_session(path)
    app.processEvents()
    replayed = panel.flow.conversation_text()
    replay_ok = "7" in replayed and "OK" in replayed
    ready = wait_until(lambda: panel.service.initialized or panel._status_state == "error")
    if not ready or not replay_ok:
        print(f"replay={replay_ok} ready={ready} status={panel.header.status.text.text()!r}")
        print(f"conversation={replayed[:400]!r}")
        print("FAIL: reopening did not restore the history")
        return 1

    if not send_and_wait(panel, "What number did I ask you to remember? Reply with just the number."):
        print("FAIL: follow-up turn did not finish")
        return 1
    answer = panel.flow.conversation_text()
    ok = "7" in answer and panel._status_state != "error"
    print(f"status={panel.header.status.text.text()!r}")
    print(f"conversation_tail={answer[-300:]!r}")
    print("PASS: session switch cleared, replayed history and restored context"
          if ok else "FAIL: context was not restored after switching")
    window.close()
    app.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
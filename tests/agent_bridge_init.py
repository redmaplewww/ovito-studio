"""Real bridge handshake through twin: SDK import, provider registration, session creation.

This deliberately performs no LLM completion; the only model interaction is
Pi's credential/availability bookkeeping.  A model round-trip is exercised only
by the dialog's explicit "测试连接" button.
"""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-test-"))

from PySide6 import QtCore, QtWidgets

from ovito_studio.agent.service import AgentService, default_config


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    service = AgentService()
    outcome = {}
    loop = QtCore.QEventLoop()

    def ready(event):
        outcome.update(ok=True, event=event)
        loop.quit()

    def failed(message):
        outcome.update(ok=False, message=message)
        loop.quit()

    service.ready.connect(ready)
    service.failed.connect(failed)
    service.start(default_config())
    QtCore.QTimer.singleShot(90_000, loop.quit)
    loop.exec()

    if outcome.get("ok"):
        print(f"PASS: bridge ready; session={service.session_path or '(new, not yet persisted)'}")
        code = 0
    else:
        print(f"FAIL: {outcome.get('message') or 'timed out waiting for the bridge (no fake fallback used)'}")
        code = 1

    service.stop()
    app.quit()
    return code


if __name__ == "__main__":
    sys.exit(main())
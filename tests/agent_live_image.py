"""Real image-input check against the configured vision-capable endpoint."""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-test-"))

from PySide6 import QtCore, QtWidgets

from ovito_studio.agent.service import AgentService, default_config


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    config = default_config()
    config["supports_images"] = True
    service = AgentService()
    ready, result, sent = {}, {}, {"value": False}
    loop = QtCore.QEventLoop()
    service.ready.connect(lambda event: ready.update(event))
    service.failed.connect(lambda message: result.update(ok=False, message=message))
    service.event.connect(lambda event: (
        result.update(ok=bool(event.get("ok")), message=event.get("message", ""),
                      reply=event.get("reply", ""))
        if event.get("type") == "connection_test_done" else None))

    def poll():
        if ready and not result and not sent["value"]:
            sent["value"] = True
            service.test_connection(True)
        if result:
            loop.quit()

    service.start(config)
    timer = QtCore.QTimer()
    timer.timeout.connect(poll)
    timer.start(500)
    QtCore.QTimer.singleShot(150_000, loop.quit)
    loop.exec()
    timer.stop()

    if result.get("ok"):
        print(f"PASS: real image input; reply={result.get('reply', '').strip()[:160]!r}")
        code = 0
    else:
        print(f"FAIL: image input not accepted by this endpoint/model: "
              f"{result.get('message') or 'no connection_test_done event'}")
        code = 1
    service.stop()
    app.quit()
    return code


if __name__ == "__main__":
    sys.exit(main())
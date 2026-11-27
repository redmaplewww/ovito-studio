"""Real image turn in a persistent session; verify Pi stores image blocks in JSONL."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-test-"))

from PySide6 import QtCore, QtWidgets

from ovito_studio.agent.service import AgentService, default_config

PNG = ("iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAAKklEQVR42mO4IydHU8QwasGoBaMWjFowasGoBaMWjFow"
       "asGoBaMWDBULAJI2YD30P/0LAAAAAElFTkSuQmCC")


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    service = AgentService()
    ready = QtCore.QEventLoop()
    outcome = {}
    service.ready.connect(lambda event: (outcome.update(event), ready.quit()))
    service.failed.connect(lambda message: (outcome.update(message=message), ready.quit()))
    service.start(default_config())
    QtCore.QTimer.singleShot(120_000, ready.quit)
    ready.exec()
    if not service.initialized:
        print(f"FAIL: {outcome.get('message') or 'worker did not start'}")
        return 1

    finished = {}
    loop = QtCore.QEventLoop()

    def on_event(event):
        if event.get("type") == "turn_end":
            finished["path"] = event.get("sessionPath", "")
            loop.quit()
        elif event.get("type") == "error":
            finished["error"] = event.get("message", "")

    service.event.connect(on_event)
    service.prompt("Answer in one word: is this image dark or light?",
                   [{"mimeType": "image/png", "data": PNG}])
    QtCore.QTimer.singleShot(180_000, loop.quit)
    loop.exec()
    service.stop()

    path = Path(finished.get("path", ""))
    if not path.is_file():
        print(f"FAIL: no persisted session: {finished}")
        return 1
    has_image = False
    for line in path.open("r", encoding="utf-8"):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        message = entry.get("message") or {}
        content = message.get("content")
        if isinstance(content, list) and any(part.get("type") == "image" and part.get("data") for part in content):
            has_image = True
            break
    ok = has_image and not finished.get("error")
    print(f"session={path.name} size={path.stat().st_size} image_block={has_image} error={finished.get('error')!r}")
    print("PASS: image content is persisted in the local JSONL" if ok
          else "FAIL: image content was not found in the JSONL")
    app.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
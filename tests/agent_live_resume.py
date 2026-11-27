"""Real persistence check: create a session, stop the worker, reopen the JSONL,
and verify the model still sees the earlier conversation."""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-test-"))

from PySide6 import QtCore, QtWidgets

from ovito_studio.agent.service import AgentService, default_config


def run_turn(service: AgentService, prompt: str, timeout_ms: int = 240_000) -> tuple[str, str]:
    text = {"value": ""}
    loop = QtCore.QEventLoop()

    def on_event(event):
        if event.get("type") == "text_delta":
            text["value"] += str(event.get("delta", ""))
        elif event.get("type") in ("turn_end", "cancelled"):
            loop.quit()

    unsubscribe = service.event.connect(on_event)
    service.prompt(prompt, [])
    QtCore.QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    service.event.disconnect(unsubscribe)
    return text["value"].strip(), service.session_path


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    config = default_config()

    first = AgentService()
    ready = QtCore.QEventLoop()
    first.ready.connect(lambda _event: ready.quit())
    first.failed.connect(lambda message: (print(f"start failed: {message}"), ready.quit()))
    first.start(config)
    QtCore.QTimer.singleShot(120_000, ready.quit)
    ready.exec()
    if not first.initialized:
        print("FAIL: first worker did not start")
        return 1
    answer_one, session_path = run_turn(first, "Remember the number 42 for later. Reply with OK only.")
    first.stop()
    print(f"first answer={answer_one[:80]!r} session={session_path}")

    if not session_path:
        print("FAIL: no session file was persisted")
        return 1

    second = AgentService()
    ready_two = QtCore.QEventLoop()
    second.ready.connect(lambda _event: ready_two.quit())
    second.failed.connect(lambda message: (print(f"reopen failed: {message}"), ready_two.quit()))
    second.start(config, session_path)
    QtCore.QTimer.singleShot(120_000, ready_two.quit)
    ready_two.exec()
    if not second.initialized:
        print("FAIL: reopened worker did not start")
        return 1
    answer_two, _ = run_turn(second, "What number did I ask you to remember? Reply with just the number.")
    second.stop()

    ok = "42" in answer_two
    print(f"second answer={answer_two[:120]!r}")
    print("PASS: JSONL session restored the prior context" if ok else "FAIL: prior context was not restored")
    app.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
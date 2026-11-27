"""Real LLM tool round-trip: model -> bridge -> host OVITO scene -> model -> answer.

Phase 1 reads the scene; phase 2 requests a mutation that the test approves the
same way the GUI would.  No mock provider and no stubbed tool result.
Requires ``twin`` unlocked.
"""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-test-"))

import ovito_studio  # noqa: F401
from PySide6 import QtCore, QtWidgets

from ovito_studio.agent.host_tools import HostTools
from ovito_studio.agent.service import AgentService, default_config
from ovito_studio.ui.main_window import MainWindow

READ_ONLY = {"get_scene_summary", "get_particle_summary", "list_modifiers", "list_modifiers_catalog"}


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window = MainWindow()
    window.load_path(os.path.abspath("testdata/fcc_traj.dump"))
    window.load_path(os.path.abspath("testdata/fcc108.xyz"))

    service = AgentService()
    host = HostTools(window.session, window.grid, window)
    state = {"phase": 0, "text": "", "tools": [], "errors": [],
             "read_answer": "", "write_answer": ""}
    loop = QtCore.QEventLoop()

    def reply(request_id, result=None, error=""):
        service.reply_host(request_id, result=result, error=error)

    def on_ready(_event):
        state["phase"] = 1
        service.prompt(
            "Use the get_scene_summary tool first, then answer in one short sentence: "
            "exactly how many pipelines are loaded?", [])

    def on_event(event):
        kind = event.get("type")
        if kind == "text_delta":
            state["text"] += str(event.get("delta", ""))
        elif kind == "tool_request":
            name = str(event.get("name"))
            request_id = str(event.get("requestId"))
            state["tools"].append(name)
            if name in READ_ONLY:
                host.dispatch(name, event.get("arguments") or {}, request_id, reply)
            elif name == "add_modifier":
                host.dispatch(name, event.get("arguments") or {}, request_id, reply)
                host.approve(request_id, True)  # user-approved in the GUI by a dialog
            else:
                reply(request_id, error="Test harness denies this tool")
        elif kind == "error":
            state["errors"].append(str(event.get("message", "")))
        elif kind == "turn_end":
            state["text"] = state["text"].strip()
            if state["phase"] == 1:
                state["read_answer"] = state["text"]
                state["text"] = ""
                state["phase"] = 2
                service.prompt(
                    "Call add_modifier with modifier_class SliceModifier on the current pipeline, "
                    "then state the resulting number of modifiers in one short sentence.", [])
            else:
                state["write_answer"] = state["text"]
                loop.quit()

    service.ready.connect(on_ready)
    service.event.connect(on_event)
    service.failed.connect(lambda message: (state["errors"].append(message), loop.quit()))
    service.start(default_config())
    QtCore.QTimer.singleShot(300_000, loop.quit)
    loop.exec()

    modifier_count = len(window.session.current.modifiers)
    print(f"tools={state['tools']} errors={state['errors']}")
    print(f"read={state['read_answer'][:200]!r}")
    print(f"write={state['write_answer'][:200]!r} modifiers={modifier_count}")
    ok = (
        "get_scene_summary" in state["tools"]
        and "add_modifier" in state["tools"]
        and "2" in state["read_answer"]
        and modifier_count == 1
        and not state["errors"]
    )
    print("PASS: real model read the scene and performed an approved mutation"
          if ok else "FAIL: live tool turn did not meet the assertions")
    service.stop()
    window.close()
    app.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
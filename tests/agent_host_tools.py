"""Host-tool allowlist, approval gate and data summaries against a real OVITO scene."""
import os
import sys

import ovito
from PySide6 import QtWidgets

from ovito_studio.ui.main_window import MainWindow
from ovito_studio.agent.host_tools import HostTools


class Replies:
    def __init__(self):
        self.items = {}

    def __call__(self, request_id, result=None, error=""):
        self.items[request_id] = {"result": result, "error": error}


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window = MainWindow()
    window.load_path(os.path.abspath("testdata/fcc_traj.dump"))
    window.load_path(os.path.abspath("testdata/fcc108.xyz"))
    replies = Replies()
    host = HostTools(window.session, window.grid, window)
    completed = []
    host.tool_completed.connect(lambda name, result, error, message: completed.append((name, error)))

    # Read-only tools run immediately, without approval.
    host.dispatch("get_scene_summary", {}, "r1", replies)
    assert replies.items["r1"]["error"] == "", replies.items["r1"]
    summary = replies.items["r1"]["result"]
    assert summary["pipeline_count"] == 2 and summary["current_pipeline"] == 1, summary
    assert ("get_scene_summary", False) in completed, completed

    host.dispatch("get_particle_summary", {"pipeline_index": 1}, "r2", replies)
    assert replies.items["r2"]["error"] == "", replies.items["r2"]
    particles = replies.items["r2"]["result"]
    assert particles["particle_count"] > 0 and particles["properties"], particles

    host.dispatch("get_property_counts",
                  {"pipeline_index": 1, "property": "Particle Type"}, "r2b", replies)
    counts = replies.items["r2b"]["result"]
    assert counts["total"] == particles["particle_count"]
    assert sum(item["count"] for item in counts["counts"]) == counts["total"]

    # A real RDF table must be discoverable and summarized with a first peak.
    from ovito.modifiers import CoordinationAnalysisModifier
    rdf_pipe = window.session.pipelines[1]
    rdf_pipe.modifiers.append(CoordinationAnalysisModifier())
    window.session.invalidate()
    host.dispatch("get_tables", {"pipeline_index": 1}, "r2c", replies)
    table_names = replies.items["r2c"]["result"]["table_names"]
    assert table_names, replies.items["r2c"]
    host.dispatch("get_tables", {"pipeline_index": 1, "name": table_names[0]}, "r2d", replies)
    table = replies.items["r2d"]["result"]["tables"][0]
    assert table["points"] > 1 and table["columns"] and table["columns"][0]["first_peak"], table

    host.dispatch("list_modifiers_catalog", {}, "r3", replies)
    names = {item["class"] for item in replies.items["r3"]["result"]["modifiers"]}
    assert "SliceModifier" in names and "PythonScriptModifier" not in names

    # Unknown tools are refused outright.
    host.dispatch("exec_python", {"code": "print(1)"}, "r4", replies)
    assert replies.items["r4"]["error"], "unknown tool must be refused"

    # Mutations wait for explicit approval; before approval nothing changes.
    before = len(window.session.current.modifiers)
    host.dispatch("add_modifier", {"modifier_class": "SliceModifier"}, "r5", replies)
    assert "r5" not in replies.items, "mutating tool must block on approval"
    assert len(window.session.current.modifiers) == before
    host.approve("r5", False)
    assert "r5" in replies.items and "declined" in replies.items["r5"]["error"]
    assert ("add_modifier", True) in completed, completed
    assert len(window.session.current.modifiers) == before

    host.dispatch("add_modifier", {"modifier_class": "SliceModifier"}, "r6", replies)
    host.approve("r6", True)
    assert replies.items["r6"]["error"] == "", replies.items["r6"]
    assert len(window.session.current.modifiers) == before + 1

    # Python script modifier is never addable through the host tool.
    host.dispatch("add_modifier", {"modifier_class": "PythonScriptModifier"}, "r7", replies)
    host.approve("r7", True)
    assert "not in the safe catalogue" in replies.items["r7"]["error"]
    assert len(window.session.current.modifiers) == before + 1

    # Frame and view operations validate their inputs.
    window.session.set_current(window.session.pipelines[0])
    host.dispatch("set_frame", {"frame": 2}, "r8", replies)
    host.approve("r8", True)
    assert replies.items["r8"]["error"] == "" and window.session.frame == 2

    host.dispatch("set_view", {"view": "Top"}, "r9", replies)
    host.approve("r9", True)
    assert replies.items["r9"]["error"] == "", replies.items["r9"]
    active = window.grid.active
    assert active.vp.type == ovito.vis.Viewport.Type.Ortho and float(active.vp.camera_dir[2]) < -0.9

    host.dispatch("set_view", {"view": "Bogus"}, "r10", replies)
    host.approve("r10", True)
    assert "view must be one of" in replies.items["r10"]["error"]

    # A rejected modifier parameter leaves the object untouched.
    host.dispatch("set_modifier_parameter",
                  {"pipeline_index": 1, "modifier_index": before, "parameter": "inverse", "value": "not-bool"}, "r11", replies)
    host.approve("r11", True)
    assert "expects a boolean" in replies.items["r11"]["error"], replies.items["r11"]

    # A script modifier is never editable or toggleable through the agent.
    import ovito.modifiers as M
    script = M.PythonScriptModifier()
    script.script = "from ovito.data import *\n\ndef modify(frame, data):\n    pass\n"
    pipe = window.session.pipelines[1]
    pipe.modifiers.append(script)
    script_index = len(pipe.modifiers) - 1
    host.dispatch("toggle_modifier",
                  {"pipeline_index": 1, "modifier_index": script_index, "enabled": True}, "r13", replies)
    host.approve("r13", True)
    assert "cannot be toggled" in replies.items["r13"]["error"], replies.items["r13"]
    host.dispatch("list_modifiers", {"pipeline_index": 1}, "r14", replies)
    entry = next(m for m in replies.items["r14"]["result"]["modifiers"] if m["index"] == script_index)
    assert entry["editable"] is False and entry["parameters"] == [], entry

    recorded = []
    host.action_recorded.connect(lambda tool, args: recorded.append(tool))
    host.dispatch("fit_view", {}, "r12", replies)
    host.approve("r12", True)
    assert recorded == ["fit_view"], recorded

    print("PASS: host allowlist, approval gate, summaries and validation")
    window.close()
    app.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
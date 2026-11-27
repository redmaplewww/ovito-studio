"""Offscreen UI checks: Markdown, bubbles, tool pill, approval card, both themes."""
import os
import sys
import tempfile

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-ui-"))

import ovito_studio  # noqa: F401
from PySide6 import QtCore, QtGui, QtWidgets

from ovito_studio.agent.host_tools import describe_request
from ovito_studio.ui.agent_components import (
    ApprovalCard, AssistantMessage, ToolCallPill, UserBubble, markdown_to_html,
)
from ovito_studio.ui.main_window import MainWindow
from ovito_studio.ui.theme import ai_palette


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    light, dark = ai_palette("light"), ai_palette("dark")
    assert light["panel_bg"] != dark["panel_bg"]

    html = markdown_to_html(
        "# 结果\n\n**FCC** 与 `Other`\n\n| 类型 | 数量 |\n|---|---|\n| FCC | 10 |\n\n"
        "```python\nprint(1)\n```\n\n- 一\n- 二", light)
    assert "<table" in html and "<pre" in html and "<b>FCC</b>" in html and "<li" in html

    window = MainWindow()
    window.load_path(os.path.abspath("testdata/fcc_traj.dump"))
    window.show()
    window.open_agent()
    app.processEvents()
    panel = window.agent_panel

    flow = panel.flow
    flow.add_item(UserBubble("测试用户消息"))
    assistant = AssistantMessage("## 分析\n\n- 第一项\n- 第二项")
    assistant.apply_palette(panel.palette_map)
    flow.add_item(assistant)
    assistant.flush()
    pill = ToolCallPill("get_scene_summary", {})
    pill.apply_palette(panel.palette_map)
    flow.add_item(pill)
    pill.finish({"pipeline_count": 1})
    card = ApprovalCard("rid-1", "add_modifier", {"modifier_class": "SliceModifier"},
                        describe_request("add_modifier", {"modifier_class": "SliceModifier"}))
    card.apply_palette(panel.palette_map)
    flow.add_item(card)
    app.processEvents()
    assert not flow.welcome.isVisible()
    assert "第二项" in flow.conversation_text()
    assert "已调用" in pill.header.text()

    for theme in ("dark", "light"):
        window.set_theme(theme)
        app.processEvents()
        assert panel.palette_map is ai_palette(theme)
        assert panel.flow.container.styleSheet()
        assert panel.composer.styleSheet()
        # Message widgets must follow the theme too.
        assert assistant.palette_map["text"] == panel.palette_map["text"]
        assert card.palette_map["approval_bg"] == panel.palette_map["approval_bg"]

    card.mark_cancelled()
    assert not card.actions.isVisible()

    # Composer accepts clipboard images and viewport captures as attachments.
    image = QtGui.QImage(12, 12, QtGui.QImage.Format_RGB32)
    image.fill(QtGui.QColor("#d02020"))
    mime = QtCore.QMimeData()
    mime.setImageData(image)
    panel.composer.input.insertFromMimeData(mime)
    app.processEvents()
    assert len(panel._attachments) == 1, panel._attachments
    panel._capture_viewport()
    assert len(panel._attachments) == 2, panel._attachments
    panel._remove_attachment(0)
    assert len(panel._attachments) == 1
    panel._clear_attachments()
    assert not panel._attachments and panel.composer.attachments.isHidden()

    # Session switching API exists and replays text from JSONL.
    from ovito_studio.agent.service import AgentService, load_session_messages
    assert hasattr(AgentService, "new_session") and hasattr(AgentService, "open_session")
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as stream:
        stream.write('{"type":"session","id":"x","cwd":"."}\n')
        stream.write('{"type":"message","message":{"role":"user","content":[{"type":"text","text":"你好"}]}}\n')
        stream.write('{"type":"message","message":{"role":"assistant","content":[{"type":"text","text":"收到"}]}}\n')
        path = stream.name
    messages = load_session_messages(path)
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[1]["text"] == "收到"
    os.unlink(path)

    # History popover lists a local JSONL session.
    from ovito_studio.agent.service import SESSIONS_DIR
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    history_path = SESSIONS_DIR / "ui-test.jsonl"
    history_path.write_text(
        '{"type":"session","id":"ui","cwd":"."}\n'
        '{"type":"message","message":{"role":"user","content":[{"type":"text","text":"历史问题"}]}}\n'
        '{"type":"message","message":{"role":"assistant","content":[{"type":"text","text":"历史回答"}]}}\n',
        encoding="utf-8")
    panel._refresh_history()
    panel._show_history()
    app.processEvents()
    assert panel.history.isVisible()
    rows = [panel.history.body_layout.itemAt(i).widget()
            for i in range(panel.history.body_layout.count() - 1)]
    assert rows and rows[0] is not None
    panel.history.hide()
    history_path.unlink()

    window.close()
    app.quit()
    print("PASS: Markdown, chat components, themes, approvals and session replay")
    return 0


if __name__ == "__main__":
    sys.exit(main())
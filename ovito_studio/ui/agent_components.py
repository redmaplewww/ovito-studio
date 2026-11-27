"""Theme-aware widgets for the docked AI Assistant panel."""
from __future__ import annotations

import html
import json
import re
from datetime import datetime
from typing import Any

from PySide6 import QtCore, QtGui, QtWidgets

from .theme import ai_palette

TOOL_LABELS = {
    "get_scene_summary": "场景概览",
    "get_particle_summary": "粒子统计",
    "get_property_counts": "属性计数",
    "get_tables": "计算表格",
    "list_modifiers": "修改器栈",
    "list_modifiers_catalog": "修改器目录",
    "add_modifier": "添加修改器",
    "set_modifier_parameter": "修改参数",
    "toggle_modifier": "启停修改器",
    "move_modifier": "移动修改器",
    "set_frame": "切换帧",
    "set_view": "切换视图",
    "fit_view": "适配视图",
}


def _esc(text: str) -> str:
    return html.escape(text, quote=False)


def _inline(text: str, p: dict) -> str:
    text = _esc(text)
    text = re.sub(r"`([^`]+)`", lambda m: (
        f'<code style="background:{p["code_bg"]};color:{p["code_text"]};'
        f'font-family:Consolas,monospace;padding:1px 4px;border-radius:3px;">{m.group(1)}</code>'), text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"~~([^~]+)~~", r"<s>\1</s>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                  rf'<a href="\2" style="color:{p["link"]};text-decoration:none;">\1</a>', text)
    return text


def markdown_to_html(markdown: str, p: dict) -> str:
    """Compact Markdown renderer with tables/code, themed via inline colours."""
    text_color, muted = p["text"], p["muted"]
    body = [f'<div style="color:{text_color};font-family:\'Segoe UI\',\'Microsoft YaHei UI\',sans-serif;'
            f'font-size:13px;line-height:1.55;">']
    lines = markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    i = 0
    paragraph: list[str] = []

    def flush_paragraph():
        nonlocal paragraph
        if paragraph:
            body.append(f'<p style="margin:0 0 7px 0;">{"<br>".join(_inline(x, p) for x in paragraph)}</p>')
            paragraph = []

    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            flush_paragraph()
            language = line.strip()[3:].strip()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            body.append(
                f'<pre style="background:{p["code_bg"]};color:{p["code_text"]};'
                f'border:1px solid {p["code_border"]};border-radius:6px;padding:8px;'
                f'font-family:Consolas,monospace;font-size:12px;white-space:pre-wrap;margin:4px 0 8px 0;">'
                + _esc("\n".join(code)) + "</pre>")
            continue
        if line.strip() == "":
            flush_paragraph()
            i += 1
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            flush_paragraph()
            level = len(heading.group(1))
            size = {1: 18, 2: 16, 3: 15, 4: 14, 5: 13, 6: 13}[level]
            body.append(f'<div style="font-weight:700;font-size:{size}px;margin:8px 0 5px 0;">'
                        f'{_inline(heading.group(2), p)}</div>')
            i += 1
            continue
        if re.match(r"^\s*([-*_])\1\1+\s*$", line):
            flush_paragraph()
            body.append(f'<hr style="border:none;border-top:1px solid {p["table_border"]};margin:8px 0;">')
            i += 1
            continue
        if line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(
                r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            flush_paragraph()
            header = [cell.strip() for cell in line.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([cell.strip() for cell in lines[i].strip().strip("|").split("|")])
                i += 1
            body.append(f'<table cellspacing="0" cellpadding="5" style="border-collapse:collapse;'
                        f'width:100%;margin:5px 0 9px 0;font-size:12px;">')
            body.append("<tr>" + "".join(
                f'<th style="background:{p["code_bg"]};border:1px solid {p["table_border"]};'
                f'padding:4px 6px;text-align:left;">{_inline(cell, p)}</th>' for cell in header) + "</tr>")
            for row in rows:
                body.append("<tr>" + "".join(
                    f'<td style="border:1px solid {p["table_border"]};padding:4px 6px;">{_inline(cell, p)}</td>'
                    for cell in row) + "</tr>")
            body.append("</table>")
            continue
        quote = re.match(r"^\s*>\s?(.*)$", line)
        if quote:
            flush_paragraph()
            quoted = []
            while i < len(lines):
                match = re.match(r"^\s*>\s?(.*)$", lines[i])
                if not match:
                    break
                quoted.append(match.group(1))
                i += 1
            body.append(f'<blockquote style="border-left:3px solid {p["quote_border"]};'
                        f'margin:4px 0 8px 0;padding:2px 10px;color:{muted};">'
                        + "<br>".join(_inline(x, p) for x in quoted) + "</blockquote>")
            continue
        list_match = re.match(r"^\s*([-*+]|\d+\.)\s+(.*)$", line)
        if list_match:
            flush_paragraph()
            ordered = list_match.group(1)[0].isdigit()
            items = []
            while i < len(lines):
                match = re.match(r"^\s*([-*+]|\d+\.)\s+(.*)$", lines[i])
                if not match or match.group(1)[0].isdigit() != ordered:
                    break
                items.append(match.group(2))
                i += 1
            tag = "ol" if ordered else "ul"
            body.append(f'<{tag} style="margin:2px 0 8px 18px;padding:0;">' + "".join(
                f'<li style="margin:2px 0;">{_inline(item, p)}</li>' for item in items) + f"</{tag}>")
            continue
        paragraph.append(line)
        i += 1
    flush_paragraph()
    body.append("</div>")
    return "".join(body)


class WelcomeView(QtWidgets.QWidget):
    prompt_chosen = QtCore.Signal(str, bool)

    PROMPTS = [
        ("总结当前帧的粒子与属性", False),
        ("给当前管线添加 CNA 分析", False),
        ("解释当前修改器栈", False),
        ("分析当前视口画面", True),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.palette_map = ai_palette("light")
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.addStretch(1)
        self.card = QtWidgets.QFrame()
        self.card.setObjectName("welcomeCard")
        self.card.setMaximumWidth(360)
        card = QtWidgets.QVBoxLayout(self.card)
        card.setContentsMargins(18, 18, 18, 18)
        card.setSpacing(8)
        self.icon = QtWidgets.QLabel("✦")
        self.icon.setAlignment(QtCore.Qt.AlignHCenter)
        card.addWidget(self.icon)
        self.title = QtWidgets.QLabel("OVITO AI Assistant")
        self.title.setAlignment(QtCore.Qt.AlignHCenter)
        card.addWidget(self.title)
        self.subtitle = QtWidgets.QLabel(
            "读取当前场景、修改器与计算表格，并在你确认后执行后处理操作。")
        self.subtitle.setWordWrap(True)
        self.subtitle.setAlignment(QtCore.Qt.AlignHCenter)
        card.addWidget(self.subtitle)
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        for index, (text, capture) in enumerate(self.PROMPTS):
            button = QtWidgets.QToolButton()
            button.setText(text)
            button.setObjectName("promptChip")
            button.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
            button.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
            button.clicked.connect(lambda _=False, t=text, c=capture: self.prompt_chosen.emit(t, c))
            grid.addWidget(button, index // 2, index % 2)
        card.addLayout(grid)
        outer.addWidget(self.card, 0, QtCore.Qt.AlignHCenter)
        outer.addStretch(1)

    def apply_palette(self, p: dict):
        self.palette_map = p
        self.icon.setStyleSheet(f"color:{p['accent']};font-size:26px;background:transparent;")
        self.title.setStyleSheet(f"color:{p['text']};font-size:15px;font-weight:700;background:transparent;")
        self.subtitle.setStyleSheet(f"color:{p['muted']};font-size:11px;background:transparent;")
        self.setStyleSheet(
            f"QFrame#welcomeCard {{ background:{p['assistant_bg']}; border:1px solid {p['assistant_border']};"
            f" border-radius:12px; }}"
            f"QToolButton#promptChip {{ background:{p['chip_bg']}; border:1px solid {p['chip_border']};"
            f" border-radius:12px; padding:6px 8px; color:{p['text']}; font-size:11px; text-align:left; }}"
            f"QToolButton#promptChip:hover {{ background:{p['chip_hover']}; border-color:{p['accent']}; }}")


class UserBubble(QtWidgets.QWidget):
    def __init__(self, text: str, images: list[QtGui.QPixmap] | None = None, parent=None):
        super().__init__(parent)
        self.palette_map = ai_palette("light")
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        self.bubble = QtWidgets.QFrame()
        self.bubble.setObjectName("userBubble")
        box = QtWidgets.QVBoxLayout(self.bubble)
        box.setContentsMargins(12, 8, 12, 8)
        box.setSpacing(5)
        if images:
            strip = QtWidgets.QHBoxLayout()
            strip.setSpacing(4)
            for pixmap in images[:4]:
                label = QtWidgets.QLabel()
                label.setPixmap(pixmap.scaled(56, 56, QtCore.Qt.KeepAspectRatioByExpanding,
                                              QtCore.Qt.SmoothTransformation))
                label.setFixedSize(56, 56)
                label.setScaledContents(True)
                strip.addWidget(label)
            strip.addStretch(1)
            box.addLayout(strip)
        self.label = QtWidgets.QLabel()
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        self.label.setText(_esc(text).replace("\n", "<br>"))
        box.addWidget(self.label)
        row.addWidget(self.bubble)

    def set_flow_width(self, width: int):
        self.bubble.setMaximumWidth(max(180, int(width * 0.85)))

    def apply_palette(self, p: dict):
        self.palette_map = p
        self.bubble.setStyleSheet(
            f"QFrame#userBubble {{ background:{p['user_bg']}; border-radius:12px; }}")
        self.label.setStyleSheet(f"color:{p['user_text']};font-size:13px;background:transparent;")


class AssistantMessage(QtWidgets.QWidget):
    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self.palette_map = ai_palette("light")
        self._raw = text
        self._timer = QtCore.QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(90)
        self._timer.timeout.connect(self._render)
        outer = QtWidgets.QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.container = QtWidgets.QWidget()
        self.container.setObjectName("assistantContainer")
        box = QtWidgets.QVBoxLayout(self.container)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(1)
        top = QtWidgets.QHBoxLayout()
        top.setContentsMargins(2, 0, 2, 0)
        self.author = QtWidgets.QLabel("OVITO Assistant")
        top.addWidget(self.author)
        top.addStretch(1)
        self.copy_button = QtWidgets.QToolButton()
        self.copy_button.setText("⧉")
        self.copy_button.setToolTip("复制 Markdown")
        self.copy_button.setObjectName("copyButton")
        self.copy_button.clicked.connect(self._copy)
        top.addWidget(self.copy_button)
        box.addLayout(top)
        self.browser = QtWidgets.QTextBrowser()
        self.browser.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.browser.setReadOnly(True)
        self.browser.setOpenExternalLinks(True)
        self.browser.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.browser.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.browser.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.browser.setStyleSheet("QTextBrowser { background: transparent; border: none; }")
        self.browser.setContextMenuPolicy(QtCore.Qt.DefaultContextMenu)
        box.addWidget(self.browser)
        outer.addWidget(self.container, 1)
        outer.addStretch(0)
        self._render()

    def set_text(self, text: str):
        self._raw = text
        self._timer.start()

    def append(self, delta: str):
        self._raw += delta
        if not self._timer.isActive():
            self._timer.start()

    def flush(self):
        self._timer.stop()
        self._render()

    def raw_text(self) -> str:
        return self._raw

    def _render(self):
        p = self.palette_map
        self.browser.setHtml(markdown_to_html(self._raw, p))
        self._sync_height()
        QtCore.QTimer.singleShot(0, self._sync_height)

    def _sync_height(self):
        width = max(120, self.browser.viewport().width())
        self.browser.document().setTextWidth(width)
        height = self.browser.document().documentLayout().documentSize().height()
        self.browser.setFixedHeight(max(24, int(height) + 6))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_height()

    def set_flow_width(self, width: int):
        self.container.setMaximumWidth(max(220, int(width * 0.92)))

    def _copy(self):
        QtWidgets.QApplication.clipboard().setText(self._raw)
        self.copy_button.setText("✓")
        QtCore.QTimer.singleShot(1200, lambda: self.copy_button.setText("⧉"))

    def apply_palette(self, p: dict):
        self.palette_map = p
        self.author.setStyleSheet(f"color:{p['accent']};font-size:11px;font-weight:700;background:transparent;")
        self.copy_button.setStyleSheet(
            f"QToolButton#copyButton {{ color:{p['muted']};border:none;background:transparent;padding:0 3px; }}"
            f"QToolButton#copyButton:hover {{ color:{p['accent']}; }}")
        self._render()


class ToolCallPill(QtWidgets.QFrame):
    def __init__(self, name: str, arguments: dict, parent=None):
        super().__init__(parent)
        self.name = name
        self.arguments = arguments or {}
        self.palette_map = ai_palette("light")
        self._running = True
        self.setObjectName("toolPill")
        box = QtWidgets.QVBoxLayout(self)
        box.setContentsMargins(8, 4, 8, 4)
        box.setSpacing(2)
        self.header = QtWidgets.QToolButton()
        self.header.setCheckable(True)
        self.header.setObjectName("toolHeader")
        self.header.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
        self.header.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.header.toggled.connect(self._toggle_details)
        box.addWidget(self.header)
        self.details = QtWidgets.QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(150)
        self.details.setFont(QtGui.QFont("Consolas", 9))
        self.details.setVisible(False)
        box.addWidget(self.details)
        self._update_header()

    def _label(self) -> str:
        return TOOL_LABELS.get(self.name, self.name)

    def _update_header(self):
        if self._running:
            text = f"◌ 正在执行 · {self._label()}"
        elif self._error:
            text = f"✕ {self._label()} 失败"
        else:
            text = f"✓ 已调用 {self._label()}"
        arrow = "▾" if self.details.isVisible() else "▸"
        self.header.setText(f"{text}   {arrow}")

    def _toggle_details(self, shown: bool):
        self.details.setVisible(shown)
        self._update_header()

    def start(self):
        self._running = True
        self._error = False
        self._update_header()

    def finish(self, result: Any = None, error: str = "", message: str = ""):
        self._running = False
        self._error = bool(error or message)
        payload = [f"工具: {self.name}"]
        try:
            payload.append("参数: " + json.dumps(self.arguments, ensure_ascii=False, indent=1))
        except Exception:
            payload.append("参数: <unserializable>")
        if error or message:
            payload.append("错误: " + (error or message))
        elif result is not None:
            try:
                text = json.dumps(result, ensure_ascii=False, indent=1)
            except Exception:
                text = str(result)
            payload.append("结果: " + (text[:6000] + ("…" if len(text) > 6000 else "")))
        self.details.setPlainText("\n".join(payload))
        self._update_header()

    def set_flow_width(self, width: int):
        self.setMaximumWidth(int(width * 0.92))

    def apply_palette(self, p: dict):
        self.palette_map = p
        self.setStyleSheet(
            f"QFrame#toolPill {{ background:{p['tool_bg']}; border:1px solid {p['tool_border']};"
            f" border-radius:9px; }}"
            f"QToolButton#toolHeader {{ color:{p['tool_text']};border:none;background:transparent;"
            f"text-align:left;padding:1px 2px;font-size:11px; }}"
            f"QToolButton#toolHeader:hover {{ color:{p['accent']}; }}")
        self.details.setStyleSheet(
            f"QPlainTextEdit {{ background:{p['code_bg']};color:{p['code_text']};"
            f"border:1px solid {p['code_border']};border-radius:6px;padding:4px;font-size:10px; }}")


class ApprovalCard(QtWidgets.QFrame):
    decided = QtCore.Signal(str, bool)

    def __init__(self, request_id: str, tool: str, args: dict, summary: str, parent=None):
        super().__init__(parent)
        self.request_id = request_id
        self.tool = tool
        self.args = args or {}
        self.palette_map = ai_palette("light")
        self._handled = False
        self.setObjectName("approvalCard")
        box = QtWidgets.QVBoxLayout(self)
        box.setContentsMargins(12, 9, 12, 9)
        box.setSpacing(5)
        self.title = QtWidgets.QLabel("⚠ 需要你确认")
        box.addWidget(self.title)
        self.summary = QtWidgets.QLabel(summary)
        self.summary.setWordWrap(True)
        box.addWidget(self.summary)
        params = []
        for key, value in list(self.args.items())[:8]:
            text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
            if len(text) > 120:
                text = text[:120] + "…"
            params.append(f"{key}: {text}")
        if params:
            self.params = QtWidgets.QLabel("\n".join(params))
            self.params.setWordWrap(True)
            self.params.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            box.addWidget(self.params)
        self.details_button = QtWidgets.QToolButton()
        self.details_button.setText("查看原始 JSON ▾")
        self.details_button.setCheckable(True)
        self.details_button.setObjectName("linkButton")
        self.details_button.toggled.connect(self._toggle_details)
        box.addWidget(self.details_button, 0, QtCore.Qt.AlignLeft)
        self.details = QtWidgets.QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(130)
        self.details.setFont(QtGui.QFont("Consolas", 9))
        self.details.setPlainText(json.dumps({"tool": tool, "arguments": self.args}, ensure_ascii=False, indent=2))
        self.details.setVisible(False)
        box.addWidget(self.details)
        self.actions = QtWidgets.QWidget()
        row = QtWidgets.QHBoxLayout(self.actions)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        self.deny = QtWidgets.QPushButton("拒绝")
        self.allow = QtWidgets.QPushButton("允许执行")
        self.allow.setObjectName("primary")
        self.deny.clicked.connect(lambda: self._decide(False))
        self.allow.clicked.connect(lambda: self._decide(True))
        row.addWidget(self.deny)
        row.addWidget(self.allow)
        box.addWidget(self.actions)
        self.status = QtWidgets.QLabel("")
        self.status.setVisible(False)
        box.addWidget(self.status)

    def _toggle_details(self, shown: bool):
        self.details.setVisible(shown)

    def _decide(self, allowed: bool):
        if self._handled:
            return
        self._handled = True
        self.actions.setVisible(False)
        self.status.setText("✓ 已允许" if allowed else "✕ 已拒绝")
        self.status.setStyleSheet(
            f"color:{self.palette_map['ok'] if allowed else self.palette_map['error']};"
            f"font-weight:600;background:transparent;")
        self.status.setVisible(True)
        self.decided.emit(self.request_id, allowed)

    def mark_cancelled(self):
        if self._handled:
            return
        self._handled = True
        self.actions.setVisible(False)
        self.status.setText("已取消")
        self.status.setStyleSheet(f"color:{self.palette_map['muted']};")
        self.status.setVisible(True)

    def set_flow_width(self, width: int):
        self.setMaximumWidth(int(width * 0.96))

    def apply_palette(self, p: dict):
        self.palette_map = p
        self.setStyleSheet(
            f"QFrame#approvalCard {{ background:{p['approval_bg']}; border:1px solid {p['approval_border']};"
            f" border-left:3px solid {p['approval_border']}; border-radius:9px; }}")
        self.title.setStyleSheet(f"color:{p['approval_text']};font-weight:700;font-size:12px;background:transparent;")
        self.summary.setStyleSheet(f"color:{p['text']};font-size:12px;background:transparent;")
        self.params.setStyleSheet(
            f"color:{p['muted']};font-family:Consolas,monospace;font-size:10px;background:transparent;")
        self.details_button.setStyleSheet(
            f"QToolButton#linkButton {{ color:{p['link']};border:none;background:transparent;"
            f"padding:0;font-size:10px;text-align:left; }}")
        self.details.setStyleSheet(
            f"QPlainTextEdit {{ background:{p['code_bg']};color:{p['code_text']};"
            f"border:1px solid {p['code_border']};border-radius:6px;padding:4px;font-size:10px; }}")
        self.deny.setStyleSheet(
            f"QPushButton {{ background:transparent;color:{p['text']};border:1px solid {p['composer_border']};"
            f"border-radius:6px;padding:4px 10px;font-size:11px; }}")
        self.allow.setStyleSheet(
            f"QPushButton {{ background:{p['accent']};color:white;border:none;border-radius:6px;"
            f"padding:5px 12px;font-size:11px;font-weight:600; }}"
            f"QPushButton:hover {{ background:{p['accent_hover']}; }}")


class MessageFlow(QtWidgets.QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.palette_map = ai_palette("light")
        self.setWidgetResizable(True)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.container = QtWidgets.QWidget()
        self.container.setObjectName("flowContainer")
        self.layout = QtWidgets.QVBoxLayout(self.container)
        self.layout.setContentsMargins(10, 8, 10, 10)
        self.layout.setSpacing(8)
        self.welcome = WelcomeView()
        self.welcome.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.layout.addWidget(self.welcome, 10)
        self.layout.addStretch(1)
        self.setWidget(self.container)
        self._items: list[QtWidgets.QWidget] = []

    def add_item(self, widget: QtWidgets.QWidget):
        self.welcome.setVisible(False)
        self.layout.insertWidget(self.layout.count() - 1, widget)
        self._items.append(widget)
        if hasattr(widget, "set_flow_width"):
            widget.set_flow_width(self.viewport().width() - 20)
        self.scroll_to_bottom()

    def show_welcome(self):
        self.welcome.setVisible(not self._items)

    def clear_messages(self):
        for widget in list(self._items):
            self.layout.removeWidget(widget)
            widget.deleteLater()
        self._items.clear()
        self.welcome.setVisible(True)

    def conversation_text(self) -> str:
        chunks = []
        for widget in self._items:
            if isinstance(widget, UserBubble):
                chunks.append(widget.label.text())
            elif isinstance(widget, AssistantMessage):
                chunks.append(widget.raw_text())
            elif isinstance(widget, ToolCallPill):
                chunks.append(widget.header.text())
        return "\n".join(chunks)

    def scroll_to_bottom(self):
        def scroll():
            bar = self.verticalScrollBar()
            bar.setValue(bar.maximum())
        QtCore.QTimer.singleShot(0, scroll)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = self.viewport().width() - 20
        for widget in self._items:
            if hasattr(widget, "set_flow_width"):
                widget.set_flow_width(width)
        if hasattr(self.welcome, "setMaximumWidth"):
            self.welcome.setMaximumWidth(width)

    def apply_palette(self, p: dict):
        self.palette_map = p
        self.setStyleSheet(
            f"QScrollArea {{ background:{p['flow_bg']};border:none; }}"
            f"QScrollArea > QWidget > QWidget {{ background:{p['flow_bg']}; }}")
        self.viewport().setStyleSheet(f"background:{p['flow_bg']};")
        self.container.setStyleSheet(f"QWidget#flowContainer {{ background:{p['flow_bg']}; }}")
        self.welcome.apply_palette(p)
        for widget in self._items:
            if hasattr(widget, "apply_palette"):
                widget.apply_palette(p)


class StatusCapsule(QtWidgets.QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._palette = ai_palette("light")
        self.setObjectName("statusCapsule")
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(7, 2, 7, 2)
        row.setSpacing(5)
        self.dot = QtWidgets.QLabel()
        self.dot.setFixedSize(8, 8)
        self.text = QtWidgets.QLabel("未连接")
        row.addWidget(self.dot)
        row.addWidget(self.text)
        self.setMaximumHeight(22)
        self.text.setMaximumWidth(96)

    def set_status(self, state: str, text: str, tooltip: str = ""):
        p = self._palette
        colors = {"idle": p["idle"], "connecting": p["warn"], "ready": p["ok"],
                  "busy": p["warn"], "error": p["error"]}
        color = colors.get(state, p["idle"])
        self.dot.setStyleSheet(f"background:{color};border-radius:4px;")
        metrics = QtGui.QFontMetrics(self.text.font())
        elided = metrics.elidedText(text, QtCore.Qt.ElideMiddle, 92)
        self.text.setText(elided)
        self.text.setToolTip(text)
        if tooltip:
            self.setToolTip(tooltip)

    def apply_palette(self, p: dict):
        self._palette = p
        self.setStyleSheet(
            f"QFrame#statusCapsule {{ background:{p['chip_bg']};border:1px solid {p['chip_border']};"
            f"border-radius:9px; }}")
        self.text.setStyleSheet(f"color:{p['muted']};font-size:10px;background:transparent;")


class HeaderBar(QtWidgets.QFrame):
    new_clicked = QtCore.Signal()
    history_clicked = QtCore.Signal()
    settings_clicked = QtCore.Signal()
    close_clicked = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._palette = ai_palette("light")
        self.setObjectName("agentHeader")
        self.setFixedHeight(40)
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(10, 4, 6, 4)
        row.setSpacing(6)
        self.icon = QtWidgets.QLabel("✦")
        self.title = QtWidgets.QLabel("AI Assistant")
        self.status = StatusCapsule()
        row.addWidget(self.icon)
        row.addWidget(self.title)
        row.addWidget(self.status)
        row.addStretch(1)
        self.btn_new = self._button("＋", "新建会话")
        self.btn_history = self._button("🕘", "历史会话")
        self.btn_scripts = self._button("📜", "操作脚本")
        self.btn_settings = self._button("⚙", "设置")
        self.btn_close = self._button("×", "收起 AI 面板")
        self.btn_new.clicked.connect(self.new_clicked)
        self.btn_history.clicked.connect(self.history_clicked)
        self.btn_settings.clicked.connect(self.settings_clicked)
        self.btn_close.clicked.connect(self.close_clicked)
        for button in (self.btn_new, self.btn_history, self.btn_scripts, self.btn_settings, self.btn_close):
            row.addWidget(button)

    def _button(self, text: str, tooltip: str) -> QtWidgets.QToolButton:
        button = QtWidgets.QToolButton()
        button.setText(text)
        button.setToolTip(tooltip)
        button.setObjectName("headerIcon")
        button.setFixedSize(25, 25)
        return button

    def set_status(self, state: str, text: str, tooltip: str = ""):
        self.status.set_status(state, text, tooltip)

    def apply_palette(self, p: dict):
        self._palette = p
        self.status._palette = p
        self.icon.setStyleSheet(f"color:{p['accent']};font-size:15px;background:transparent;")
        self.title.setStyleSheet(f"color:{p['text']};font-size:12px;font-weight:700;background:transparent;")
        self.setStyleSheet(
            f"QFrame#agentHeader {{ background:{p['header_bg']};border-bottom:1px solid {p['header_border']}; }}"
            f"QToolButton#headerIcon {{ color:{p['muted']};background:transparent;border:none;"
            f"border-radius:6px;font-size:14px;padding:0; }}"
            f"QToolButton#headerIcon:hover {{ background:{p['chip_bg']};color:{p['accent']}; }}")
        self.status.apply_palette(p)
        self.status.set_status("idle", self.status.text.text())


class ContextStrip(QtWidgets.QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._palette = ai_palette("light")
        self.setObjectName("contextStrip")
        self.setFixedHeight(24)
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(10, 0, 10, 0)
        self.label = QtWidgets.QLabel("未加载数据")
        self.label.setStyleSheet("font-size:10px;")
        row.addWidget(self.label)

    def set_text(self, text: str):
        self.label.setText(text)
        self.label.setToolTip(text)

    def apply_palette(self, p: dict):
        self._palette = p
        self.setStyleSheet(
            f"QFrame#contextStrip {{ background:{p['context_bg']};border-bottom:1px solid {p['header_border']}; }}")
        self.label.setStyleSheet(f"color:{p['context_text']};font-size:10px;background:transparent;")


class AttachmentThumb(QtWidgets.QFrame):
    removed = QtCore.Signal(int)
    WIDTH, HEIGHT = 62, 62

    def __init__(self, pixmap: QtGui.QPixmap, index: int, parent=None):
        super().__init__(parent)
        self.index = index
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setObjectName("attachmentThumb")
        lay = QtWidgets.QGridLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.image = QtWidgets.QLabel()
        self.image.setPixmap(pixmap.scaled(self.WIDTH, self.HEIGHT, QtCore.Qt.KeepAspectRatioByExpanding,
                                           QtCore.Qt.SmoothTransformation))
        self.image.setScaledContents(True)
        lay.addWidget(self.image, 0, 0)
        self.close_button = QtWidgets.QToolButton()
        self.close_button.setText("×")
        self.close_button.setFixedSize(18, 18)
        self.close_button.setObjectName("thumbClose")
        self.close_button.clicked.connect(lambda: self.removed.emit(self.index))
        lay.addWidget(self.close_button, 0, 0, QtCore.Qt.AlignTop | QtCore.Qt.AlignRight)


class ChatInput(QtWidgets.QPlainTextEdit):
    send_requested = QtCore.Signal()
    image_pasted = QtCore.Signal(QtGui.QImage)
    files_dropped = QtCore.Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText("描述任务，Ctrl/Shift+Enter 发送…")
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setAcceptDrops(True)
        self.setFixedHeight(38)
        self.textChanged.connect(self._adjust_height)
        self._adjust_height()

    def _adjust_height(self):
        doc = self.document()
        doc.setTextWidth(max(80, self.viewport().width()))
        height = doc.documentLayout().documentSize().height()
        self.setFixedHeight(max(34, min(120, int(height) + 8)))

    def keyPressEvent(self, event):
        if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter) and (
                event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.ShiftModifier)):
            self.send_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._adjust_height()

    @staticmethod
    def _image_paths(mime: QtCore.QMimeData) -> list[str]:
        if not mime.hasUrls():
            return []
        return [url.toLocalFile() for url in mime.urls()
                if url.isLocalFile() and url.toLocalFile().lower().endswith(
                    (".png", ".jpg", ".jpeg", ".webp", ".gif"))]

    def insertFromMimeData(self, source: QtCore.QMimeData):
        paths = self._image_paths(source)
        if paths:
            self.files_dropped.emit(paths)
            return
        if source.hasImage():
            image = source.imageData()
            if isinstance(image, QtGui.QImage) and not image.isNull():
                self.image_pasted.emit(image)
                return
        super().insertFromMimeData(source)

    def dragEnterEvent(self, event):
        if self._image_paths(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if self._image_paths(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event):
        paths = self._image_paths(event.mimeData())
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()
            return
        super().dropEvent(event)


class ComposerBox(QtWidgets.QFrame):
    send_requested = QtCore.Signal()
    stop_requested = QtCore.Signal()
    attach_requested = QtCore.Signal()
    capture_requested = QtCore.Signal()
    image_pasted = QtCore.Signal(QtGui.QImage)
    files_dropped = QtCore.Signal(list)
    attachment_removed = QtCore.Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._palette = ai_palette("light")
        self._busy = False
        self.setObjectName("composer")
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        box = QtWidgets.QVBoxLayout(self)
        box.setContentsMargins(10, 6, 10, 8)
        box.setSpacing(5)
        self.attachments = QtWidgets.QWidget()
        self.attachment_layout = QtWidgets.QHBoxLayout(self.attachments)
        self.attachment_layout.setContentsMargins(0, 0, 0, 0)
        self.attachment_layout.setSpacing(5)
        self.attachment_layout.addStretch(1)
        self.attachments.setVisible(False)
        box.addWidget(self.attachments)
        self.input = ChatInput()
        box.addWidget(self.input)
        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.btn_attach = QtWidgets.QToolButton()
        self.btn_attach.setText("📎")
        self.btn_attach.setToolTip("传图（也支持粘贴/拖拽图片）")
        self.btn_capture = QtWidgets.QToolButton()
        self.btn_capture.setText("📷")
        self.btn_capture.setToolTip("附当前视口画面")
        for button in (self.btn_attach, self.btn_capture):
            button.setObjectName("composerIcon")
            button.setFixedSize(26, 26)
            row.addWidget(button)
        row.addStretch(1)
        self.btn_send = QtWidgets.QToolButton()
        self.btn_send.setObjectName("sendButton")
        self.btn_send.setText("↑")
        self.btn_send.setFixedSize(34, 34)
        row.addWidget(self.btn_send)
        box.addLayout(row)
        self.btn_attach.clicked.connect(self.attach_requested)
        self.btn_capture.clicked.connect(self.capture_requested)
        self.btn_send.clicked.connect(self._send_or_stop)
        self.input.send_requested.connect(self.send_requested)
        self.input.image_pasted.connect(self.image_pasted)
        self.input.files_dropped.connect(self.files_dropped)
        self.input.installEventFilter(self)
        self._apply_style()

    def _send_or_stop(self):
        if self._busy:
            self.stop_requested.emit()
        else:
            self.send_requested.emit()

    def set_busy(self, busy: bool):
        self._busy = busy
        self.btn_send.setText("■" if busy else "↑")
        self.btn_send.setToolTip("停止生成" if busy else "发送（Ctrl/Shift+Enter）")

    def set_attachments(self, images: list[QtGui.QPixmap]):
        while self.attachment_layout.count() > 1:
            item = self.attachment_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for index, pixmap in enumerate(images):
            thumb = AttachmentThumb(pixmap, index)
            thumb.removed.connect(self.attachment_removed)
            self.attachment_layout.insertWidget(index, thumb)
        self.attachments.setVisible(bool(images))

    def clear_input(self):
        self.input.clear()

    def eventFilter(self, obj, event):
        if obj is self.input and event.type() in (QtCore.QEvent.FocusIn, QtCore.QEvent.FocusOut):
            self.setProperty("focused", event.type() == QtCore.QEvent.FocusIn)
            self.style().unpolish(self)
            self.style().polish(self)
        return super().eventFilter(obj, event)

    def _apply_style(self):
        p = self._palette
        self.setStyleSheet(
            f"QFrame#composer {{ background:{p['composer_bg']};border:1px solid {p['composer_border']};"
            f"border-radius:12px; }}"
            f"QFrame#composer[focused=\"true\"] {{ border-color:{p['accent']}; }}"
            f"QPlainTextEdit {{ background:transparent;border:none;color:{p['text']};font-size:12px;"
            f"selection-background-color:{p['selection']};selection-color:{p['text']}; }}"
            f"QToolButton#composerIcon {{ color:{p['muted']};background:transparent;border:none;"
            f"border-radius:5px;font-size:15px;padding:0; }}"
            f"QToolButton#composerIcon:hover {{ background:{p['chip_bg']};color:{p['accent']}; }}"
            f"QToolButton#sendButton {{ background:{p['accent']};color:white;border:none;"
            f"border-radius:17px;font-size:15px;font-weight:700;padding:0; }}"
            f"QToolButton#sendButton:hover {{ background:{p['accent_hover']}; }}"
            f"QFrame#attachmentThumb {{ background:{p['tool_bg']};border:1px solid {p['tool_border']};"
            f"border-radius:7px; }}"
            f"QToolButton#thumbClose {{ background:rgba(0,0,0,120);color:white;border:none;"
            f"border-radius:9px;font-size:10px;padding:0; }}")

    def apply_palette(self, p: dict):
        self._palette = p
        self._apply_style()


class HistoryPopover(QtWidgets.QFrame):
    session_chosen = QtCore.Signal(str)
    session_delete = QtCore.Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent, QtCore.Qt.Popup | QtCore.Qt.FramelessWindowHint)
        self._palette = ai_palette("light")
        self.setObjectName("historyPopover")
        self.setFixedWidth(330)
        box = QtWidgets.QVBoxLayout(self)
        box.setContentsMargins(8, 8, 8, 8)
        box.setSpacing(4)
        self.title = QtWidgets.QLabel("历史会话")
        box.addWidget(self.title)
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.scroll.setMaximumHeight(330)
        self.body = QtWidgets.QWidget()
        self.body_layout = QtWidgets.QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(2)
        self.body_layout.addStretch(1)
        self.scroll.setWidget(self.body)
        box.addWidget(self.scroll)
        self.empty = QtWidgets.QLabel("还没有本地会话")
        self.empty.setAlignment(QtCore.Qt.AlignCenter)
        box.addWidget(self.empty)
        self.apply_palette(self._palette)

    def set_sessions(self, sessions: list[dict], current_path: str = ""):
        while self.body_layout.count() > 1:
            item = self.body_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.empty.setVisible(not sessions)
        for info in sessions:
            row = QtWidgets.QFrame()
            row.setObjectName("historyRow")
            row.setProperty("current", bool(current_path) and info["path"] == current_path)
            lay = QtWidgets.QHBoxLayout(row)
            lay.setContentsMargins(4, 2, 2, 2)
            lay.setSpacing(2)
            title = (info["title"] or "未命名会话")[:34]
            stamp = datetime.fromtimestamp(info["modified"]).strftime("%m-%d %H:%M")
            open_button = QtWidgets.QToolButton()
            open_button.setObjectName("historyOpen")
            open_button.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
            open_button.setText(f"{title}\n{info['messages']} 条 · {stamp}")
            open_button.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
            open_button.clicked.connect(lambda _=False, path=info["path"]: self._choose(path))
            delete = QtWidgets.QToolButton()
            delete.setText("×")
            delete.setToolTip("删除该会话")
            delete.setObjectName("historyDelete")
            delete.setFixedSize(20, 20)
            delete.clicked.connect(lambda _=False, path=info["path"]: self.session_delete.emit(path))
            lay.addWidget(open_button, 1)
            lay.addWidget(delete)
            self.body_layout.insertWidget(self.body_layout.count() - 1, row)

    def _choose(self, path: str):
        self.hide()
        self.session_chosen.emit(path)

    def popup_at(self, button: QtWidgets.QWidget):
        point = button.mapToGlobal(QtCore.QPoint(button.width() - self.width(), button.height() + 4))
        screen = button.screen().availableGeometry()
        x = max(screen.left() + 4, min(point.x(), screen.right() - self.width() - 4))
        y = max(screen.top() + 4, min(point.y(), screen.bottom() - 380))
        self.move(x, y)
        self.show()

    def apply_palette(self, p: dict):
        self._palette = p
        self.setStyleSheet(
            f"QFrame#historyPopover {{ background:{p['assistant_bg']};border:1px solid {p['assistant_border']};"
            f"border-radius:10px; }}"
            f"QLabel {{ color:{p['text']};font-size:11px;background:transparent; }}"
            f"QScrollArea {{ background:transparent;border:none; }}"
            f"QFrame#historyRow {{ border-radius:7px; }}"
            f"QFrame#historyRow[current=\"true\"] {{ background:{p['accent_soft']}; }}"
            f"QFrame#historyRow:hover {{ background:{p['chip_bg']}; }}"
            f"QToolButton#historyOpen {{ background:transparent;border:none;text-align:left;"
            f"color:{p['text']};font-size:10px;padding:3px 4px; }}"
            f"QToolButton#historyDelete {{ background:transparent;border:none;color:{p['muted']};"
            f"border-radius:4px;font-size:12px; }}"
            f"QToolButton#historyDelete:hover {{ background:{p['approval_bg']};color:{p['error']}; }}")
        self.title.setStyleSheet(f"color:{p['muted']};font-size:10px;font-weight:700;")
        self.empty.setStyleSheet(f"color:{p['muted']};font-size:11px;padding:14px;")


class NoticeRow(QtWidgets.QLabel):
    def __init__(self, text: str, kind: str = "info", parent=None):
        super().__init__(text, parent)
        self.kind = kind
        self.setWordWrap(True)
        self.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)

    def apply_palette(self, p: dict):
        color = {"error": p["error"], "warn": p["warn"]}.get(self.kind, p["muted"])
        self.setStyleSheet(f"color:{color};font-size:11px;padding:2px 4px;background:transparent;")
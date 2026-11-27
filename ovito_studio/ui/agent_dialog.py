"""Docked AI Assistant panel: modern chat UI, inline approvals, diagnostics."""
from __future__ import annotations

import base64
import os
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from ..agent.host_tools import HostTools, describe_request
from ..agent.recipes import RecipeError, load_recipe, recipe_dir, save_recipe
from ..agent.service import AgentService, default_config, delete_session, list_sessions, load_session_messages
from .agent_components import (
    ApprovalCard, AssistantMessage, ComposerBox, ContextStrip, HeaderBar, HistoryPopover,
    MessageFlow, NoticeRow, ToolCallPill, UserBubble,
)
from .theme import ai_palette

SETTINGS = QtCore.QSettings("ovito-studio", "OVITO Studio Agent")
MAX_IMAGES = 4
MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_TOTAL_IMAGE_BYTES = 16 * 1024 * 1024


def load_config() -> dict:
    config = default_config()
    SETTINGS.beginGroup("api")
    for key in ("redmaple_path", "base_url", "model_id", "credential"):
        value = SETTINGS.value(key, config[key])
        if value:
            config[key] = str(value)
    for key in ("context_window", "max_tokens"):
        try:
            config[key] = int(SETTINGS.value(key, config[key]))
        except (TypeError, ValueError):
            pass
    supports = SETTINGS.value("supports_images", config["supports_images"])
    config["supports_images"] = str(supports).lower() in ("1", "true", "yes")
    SETTINGS.endGroup()
    return config


def save_config(config: dict) -> None:
    SETTINGS.beginGroup("api")
    for key in ("redmaple_path", "base_url", "model_id", "credential",
                "context_window", "max_tokens", "supports_images"):
        SETTINGS.setValue(key, config[key])
    SETTINGS.endGroup()
    SETTINGS.sync()


def config_from_widgets(base: dict, *, redmaple, base_url, model_id, credential,
                        context, max_tokens, supports_images) -> dict:
    return {
        "redmaple_path": redmaple.text().strip() or base["redmaple_path"],
        "base_url": base_url.text().strip().rstrip("/"),
        "model_id": model_id.text().strip(),
        "credential": credential.text().strip(),
        "context_window": context.value(),
        "max_tokens": max_tokens.value(),
        "supports_images": supports_images.isChecked(),
    }


class AgentSettingsDialog(QtWidgets.QDialog):
    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AI Assistant — 设置")
        self.resize(640, 560)
        self.config = dict(config)
        self._diag_service: AgentService | None = None
        self._diag_timer = QtCore.QTimer(self)
        self._diag_timer.setSingleShot(True)
        self._diag_timer.timeout.connect(lambda: self._diag_done(False, "诊断超时"))
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(10)

        # ---- model & endpoint -----------------------------------------
        model_group = QtWidgets.QGroupBox("模型与端点")
        form = QtWidgets.QFormLayout(model_group)
        form.setSpacing(7)
        self.base_url = QtWidgets.QLineEdit(self.config["base_url"])
        self.base_url.setPlaceholderText("https://api.openai.com/v1")
        form.addRow("API Base URL", self.base_url)
        self.model_id = QtWidgets.QLineEdit(self.config["model_id"])
        form.addRow("Model ID", self.model_id)
        self.credential = QtWidgets.QLineEdit(self.config["credential"])
        self.credential.setPlaceholderText("可选：twin 凭据条目名；或设置 OVITO_AGENT_API_KEY")
        form.addRow("twin 凭据条目", self.credential)

        self.advanced_toggle = QtWidgets.QToolButton()
        self.advanced_toggle.setText("高级选项 ▸")
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setObjectName("linkButton")
        self.advanced_toggle.toggled.connect(self._toggle_advanced)
        form.addRow("", self.advanced_toggle)
        self.advanced = QtWidgets.QWidget()
        advanced_form = QtWidgets.QFormLayout(self.advanced)
        advanced_form.setContentsMargins(0, 0, 0, 0)
        root_row = QtWidgets.QWidget()
        root_lay = QtWidgets.QHBoxLayout(root_row)
        root_lay.setContentsMargins(0, 0, 0, 0)
        self.redmaple = QtWidgets.QLineEdit(self.config["redmaple_path"])
        browse = QtWidgets.QPushButton("…")
        browse.clicked.connect(self._pick_root)
        root_lay.addWidget(self.redmaple, 1)
        root_lay.addWidget(browse)
        advanced_form.addRow("Red Maple 路径", root_row)
        self.advanced.setVisible(False)
        form.addRow(self.advanced)
        lay.addWidget(model_group)

        # ---- capability / tokens --------------------------------------
        cap_group = QtWidgets.QGroupBox("能力与 Token 上限")
        cap_form = QtWidgets.QFormLayout(cap_group)
        tokens = QtWidgets.QWidget()
        tl = QtWidgets.QHBoxLayout(tokens)
        tl.setContentsMargins(0, 0, 0, 0)
        self.context = QtWidgets.QSpinBox()
        self.context.setRange(1024, 2_000_000)
        self.context.setSingleStep(1024)
        self.context.setValue(int(self.config["context_window"]))
        self.max_tokens = QtWidgets.QSpinBox()
        self.max_tokens.setRange(1, 262144)
        self.max_tokens.setValue(int(self.config["max_tokens"]))
        tl.addWidget(QtWidgets.QLabel("上下文"))
        tl.addWidget(self.context)
        tl.addSpacing(10)
        tl.addWidget(QtWidgets.QLabel("最大输出"))
        tl.addWidget(self.max_tokens)
        tl.addStretch(1)
        cap_form.addRow("Token", tokens)
        self.supports_images = QtWidgets.QCheckBox("该端点/模型支持图片输入")
        self.supports_images.setChecked(bool(self.config["supports_images"]))
        cap_form.addRow("图片", self.supports_images)
        lay.addWidget(cap_group)

        # ---- diagnostics ----------------------------------------------
        diag_group = QtWidgets.QGroupBox("连通性诊断")
        diag = QtWidgets.QVBoxLayout(diag_group)
        diag.setSpacing(6)
        row = QtWidgets.QHBoxLayout()
        self.btn_test_text = QtWidgets.QPushButton("测试文本连接")
        self.btn_test_image = QtWidgets.QPushButton("测试图片理解")
        row.addWidget(self.btn_test_text)
        row.addWidget(self.btn_test_image)
        row.addStretch(1)
        diag.addLayout(row)
        self.diag_result = QtWidgets.QLabel("尚未测试")
        self.diag_result.setWordWrap(True)
        diag.addWidget(self.diag_result)
        self.btn_test_text.clicked.connect(lambda: self._run_diagnostic(False))
        self.btn_test_image.clicked.connect(lambda: self._run_diagnostic(True))
        lay.addWidget(diag_group)

        safety = QtWidgets.QLabel(
            "安全边界：API Key 不在此输入、不写设置或日志，仅由可信的 twin inject 注入子进程；"
            "Agent 只能读取场景/表格摘要，变更必须逐项确认；不提供 Python、shell、文件或控制台能力。")
        safety.setWordWrap(True)
        safety.setStyleSheet("color:#7a828e;font-size:11px;")
        lay.addWidget(safety)
        self.form_error = QtWidgets.QLabel("")
        self.form_error.setWordWrap(True)
        self.form_error.setStyleSheet("color:#c0392b;font-size:11px;")
        lay.addWidget(self.form_error)
        lay.addStretch(1)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel)
        buttons.button(QtWidgets.QDialogButtonBox.Save).setText("保存")
        buttons.button(QtWidgets.QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    # ------------------------------------------------------------------
    def _toggle_advanced(self, shown: bool):
        self.advanced.setVisible(shown)
        self.advanced_toggle.setText("高级选项 ▾" if shown else "高级选项 ▸")

    def _pick_root(self):
        path = QtWidgets.QFileDialog.getExistingDirectory(self, "选择 Pi SDK 目录", self.redmaple.text())
        if path:
            self.redmaple.setText(path)

    def _draft(self) -> dict:
        return config_from_widgets(
            self.config, redmaple=self.redmaple, base_url=self.base_url, model_id=self.model_id,
            credential=self.credential, context=self.context, max_tokens=self.max_tokens,
            supports_images=self.supports_images)

    def _validate(self, config: dict) -> str:
        if not config["base_url"].startswith(("http://", "https://")):
            return "API Base URL 需要以 http:// 或 https:// 开头"
        if not config["model_id"] or not config["credential"]:
            return "Model ID 与 twin 凭据条目名不能为空"
        if config["max_tokens"] >= config["context_window"]:
            return "最大输出必须小于上下文窗口"
        return ""

    def _save(self):
        config = self._draft()
        error = self._validate(config)
        if error:
            self.form_error.setText(error)
            return
        self.config = config
        save_config(config)
        self._stop_diag()
        self.accept()

    # ------------------------------------------------------------------
    def _set_diag(self, text: str, color: str = "#6b7280"):
        self.diag_result.setText(text)
        self.diag_result.setStyleSheet(f"color:{color};font-size:11px;")

    def _run_diagnostic(self, with_image: bool):
        config = self._draft()
        error = self._validate(config)
        if error:
            self._set_diag(error, "#c0392b")
            return
        self._stop_diag()
        self.btn_test_text.setEnabled(False)
        self.btn_test_image.setEnabled(False)
        label = "图片理解" if with_image else "文本连接"
        self._set_diag(f"正在通过 twin 注入凭据并测试{label}…", "#6b7280")
        service = AgentService(self)
        self._diag_service = service
        service.ready.connect(lambda _event: service.test_connection(with_image))
        service.event.connect(lambda event: self._on_diag_event(event, with_image))
        service.failed.connect(lambda message: self._diag_done(False, message))
        self._diag_timer.start(150_000)
        service.start(config)

    def _on_diag_event(self, event: dict, with_image: bool):
        if event.get("type") != "connection_test_done":
            return
        if event.get("ok"):
            reply = str(event.get("reply", "")).strip().replace("\n", " ")
            self._diag_done(True, f"{'图片理解' if with_image else '文本连接'}通过 · {reply or '（空回复）'}")
        else:
            self._diag_done(False, str(event.get("message", "未知错误")))

    def _diag_done(self, ok: bool, message: str):
        self._diag_timer.stop()
        if self._diag_service is not None:
            self._diag_service.stop()
            self._diag_service = None
        self.btn_test_text.setEnabled(True)
        self.btn_test_image.setEnabled(True)
        self._set_diag(("✓ " if ok else "✕ ") + message, "#2e9e5b" if ok else "#c0392b")

    def _stop_diag(self):
        self._diag_timer.stop()
        if self._diag_service is not None:
            self._diag_service.stop()
            self._diag_service = None

    def closeEvent(self, event):
        self._stop_diag()
        super().closeEvent(event)

    def reject(self):
        self._stop_diag()
        super().reject()


class AgentPanel(QtWidgets.QWidget):
    close_requested = QtCore.Signal()

    def __init__(self, session, grid, theme: str = "light", parent=None):
        super().__init__(parent)
        self.session = session
        self.grid = grid
        self.config = load_config()
        self.theme = theme
        self.palette_map = ai_palette(theme)
        self.service = AgentService(self)
        self.host = HostTools(session, grid, self)
        self._attachments: list[dict] = []
        self._recorded: list[dict] = []
        self._pending_prompt = None
        self._streaming = False
        self._needs_restart = False
        self._had_error = False
        self._assistant: AssistantMessage | None = None
        self._running_pills: list[ToolCallPill] = []
        self._approvals: dict[str, ApprovalCard] = {}
        self._status_state = "idle"
        self._status_text = "未连接"
        self._status_tip = ""

        self._build()
        self._wire_session()
        self._wire_service()
        self._set_status("idle", "未连接")
        self._refresh_history()
        self._update_context()
        self.apply_theme(theme)

    # ------------------------------------------------------------------ layout
    def _build(self):
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.header = HeaderBar()
        self.context = ContextStrip()
        self.flow = MessageFlow()
        lay.addWidget(self.header)
        lay.addWidget(self.context)
        lay.addWidget(self.flow, 1)
        self.composer = ComposerBox()
        wrapper = QtWidgets.QWidget()
        wrapper_lay = QtWidgets.QVBoxLayout(wrapper)
        wrapper_lay.setContentsMargins(8, 6, 8, 8)
        wrapper_lay.addWidget(self.composer)
        lay.addWidget(wrapper)

        self.script_menu = QtWidgets.QMenu(self)
        action_save = self.script_menu.addAction("保存本轮操作为脚本…")
        action_save.triggered.connect(self._save_recipe)
        action_run = self.script_menu.addAction("运行脚本…")
        action_run.triggered.connect(self._run_recipe)
        self.header.btn_scripts.setMenu(self.script_menu)
        self.header.btn_scripts.setPopupMode(QtWidgets.QToolButton.InstantPopup)

        self.history = HistoryPopover(self)

        self.header.new_clicked.connect(self._new_session)
        self.header.history_clicked.connect(self._show_history)
        self.header.settings_clicked.connect(self._open_settings)
        self.header.close_clicked.connect(self.close_requested)
        self.composer.send_requested.connect(self._send)
        self.composer.stop_requested.connect(self._cancel)
        self.composer.attach_requested.connect(self._pick_images)
        self.composer.capture_requested.connect(self._capture_viewport)
        self.composer.image_pasted.connect(self._add_qimage)
        self.composer.files_dropped.connect(self._add_files)
        self.composer.attachment_removed.connect(self._remove_attachment)
        self.flow.welcome.prompt_chosen.connect(self._quick_prompt)
        self.history.session_chosen.connect(self._open_session)
        self.history.session_delete.connect(self._delete_session)

    def _wire_session(self):
        self.session.selection_changed.connect(self._update_context)
        self.session.pipelines_changed.connect(self._update_context)
        self.session.frame_changed.connect(lambda _frame: self._update_context())
        self.session.data_changed.connect(self._update_context)

    def _wire_service(self):
        self.service.ready.connect(self._on_ready)
        self.service.failed.connect(self._on_failed)
        self.service.event.connect(self._on_event)
        self.host.request_approval.connect(self._on_approval_requested)
        self.host.tool_completed.connect(self._on_tool_completed)
        self.host.action_recorded.connect(lambda tool, args: self._recorded.append(
            {"tool": tool, "arguments": args}))

    # ------------------------------------------------------------------ theme / status
    def apply_theme(self, theme: str):
        self.theme = theme
        self.palette_map = ai_palette(theme)
        self.header.apply_palette(self.palette_map)
        self.context.apply_palette(self.palette_map)
        self.flow.apply_palette(self.palette_map)
        self.composer.apply_palette(self.palette_map)
        self.history.apply_palette(self.palette_map)
        self._set_status(self._status_state, self._status_text, self._status_tip)

    def _status_tooltip(self, extra: str = "") -> str:
        lines = []
        if extra:
            lines.append(extra)
        lines.append(f"端点: {self.config.get('base_url', '')}")
        lines.append(f"凭据: {self.config.get('credential', '')}")
        return "\n".join(lines)

    def _set_status(self, state: str, text: str, extra: str = ""):
        self._status_state, self._status_text = state, text
        self._status_tip = extra
        self.header.set_status(state, text, self._status_tooltip(extra))

    def _update_context(self):
        pipe = self.session.current
        if pipe is None:
            self.context.set_text("未加载数据 · File → Open")
            return
        name = self.session.pipeline_label(pipe)
        frame = self.session.frame
        frames = self.session.num_frames(pipe)
        modifiers = len(pipe.modifiers)
        self.context.set_text(
            f"Display: {name} · 帧 {frame + 1}/{frames} · {modifiers} 个修改器")

    # ------------------------------------------------------------------ service
    def _ensure_started(self) -> bool:
        if self.service.initialized and not self._needs_restart:
            return True
        if self.service.running:
            self._set_status("connecting", "正在重启…")
            self.service.restart(self.config, self.service.session_path)
        else:
            self._set_status("connecting", "正在启动…")
            self.service.start(self.config)
        self._needs_restart = False
        return False

    def _on_ready(self, event: dict):
        self._needs_restart = False
        model = event.get("model") or self.config.get("model_id", "")
        self._set_status("ready", model, "已连接，工具调用受限")
        self._refresh_history()
        if self._pending_prompt is not None:
            text, images = self._pending_prompt
            self._pending_prompt = None
            self._dispatch_prompt(text, images)
        else:
            self.composer.set_busy(False)

    def _on_failed(self, message: str):
        self._streaming = False
        self._had_error = True
        self._pending_prompt = None
        self.composer.set_busy(False)
        self._set_status("error", "连接错误", message)
        self._flipped_notice(f"⚠ {message}", "error")
        self._assistant = None

    def _on_event(self, event: dict):
        kind = event.get("type")
        if kind == "turn_start":
            self._streaming = True
            self._had_error = False
            self._assistant = None
            self.composer.set_busy(True)
            self._set_status("busy", "生成中…")
        elif kind == "text_delta":
            self._assistant_text(str(event.get("delta", "")))
        elif kind == "tool_start":
            self._start_tool(str(event.get("name")), event.get("arguments") or {})
        elif kind == "tool_request":
            self._mark_pending_tool(str(event.get("name")), event.get("arguments") or {})
            self.host.dispatch(
                str(event.get("name")), event.get("arguments") or {},
                str(event.get("requestId")), self._reply_host)
        elif kind == "tool_end":
            if event.get("error"):
                self._finish_tool(str(event.get("name")), None, "工具执行失败", "")
        elif kind == "turn_end":
            self._finish_turn(cancelled=bool(event.get("cancelled")), session_path=event.get("sessionPath", ""))
        elif kind == "turn_settled":
            self.composer.set_busy(False)
            self._streaming = False
            if self._status_state == "busy":
                self._set_status("ready", self.config.get("model_id", ""))
        elif kind == "cancelled":
            self._finish_turn(cancelled=True)
            self._flipped_notice("⏹ 已停止本轮")
        elif kind == "error":
            message = str(event.get("message", "Agent error"))
            self._had_error = True
            self._set_status("error", "执行错误", message)
            self.flow.add_item(NoticeRow(f"⚠ {message}", "error"))
            self._assistant = None

    def _finish_turn(self, cancelled: bool = False, session_path: str = ""):
        if self._assistant is not None:
            self._assistant.flush()
        self._assistant = None
        for pill in list(self._running_pills):
            if pill._running:
                pill.finish(None, "", "未返回结果")
        self._running_pills.clear()
        self._streaming = False
        self.composer.set_busy(False)
        if cancelled:
            self._set_status("idle", "已停止")
        elif self._had_error:
            self._set_status("error", "执行错误")
        else:
            self._set_status("ready", self.config.get("model_id", ""))
        if session_path:
            self.service.session_path = session_path
        self._refresh_history()

    def _reply_host(self, request_id: str, result=None, error: str = ""):
        self.service.reply_host(request_id, result=result, error=error)

    # ------------------------------------------------------------------ messages
    def _assistant_text(self, delta: str):
        if not delta:
            return
        if self._assistant is None:
            self._assistant = AssistantMessage()
            self._assistant.apply_palette(self.palette_map)
            self.flow.add_item(self._assistant)
        self._assistant.append(delta)
        self.flow.scroll_to_bottom()

    def _start_tool(self, name: str, args: dict):
        self._assistant = None
        pill = ToolCallPill(name, args)
        pill.apply_palette(self.palette_map)
        self.flow.add_item(pill)
        self._running_pills.append(pill)

    def _mark_pending_tool(self, name: str, args: dict):
        for pill in reversed(self._running_pills):
            if pill.name == name and pill._running:
                pill.arguments = args or {}
                return

    def _on_tool_completed(self, name: str, result, is_error: bool, message: str):
        for pill in self._running_pills:
            if pill.name == name and pill._running:
                pill.finish(result, message if is_error else "", message if is_error else "")
                self._running_pills.remove(pill)
                return
        if is_error and message:
            self.flow.add_item(NoticeRow(f"⚠ {message}", "warn"))

    def _finish_tool(self, name: str, result, error: str, message: str):
        for pill in self._running_pills:
            if pill.name == name and pill._running:
                pill.finish(result, error, message)
                self._running_pills.remove(pill)
                return

    def _on_approval_requested(self, request_id: str, name: str, args: dict):
        card = ApprovalCard(request_id, name, args, describe_request(name, args))
        card.apply_palette(self.palette_map)
        card.decided.connect(self._on_approval_decision)
        self._approvals[request_id] = card
        self.flow.add_item(card)
        self._set_status("busy", "等待确认…")

    def _on_approval_decision(self, request_id: str, allowed: bool):
        self.host.approve(request_id, allowed)
        self._approvals.pop(request_id, None)
        if self._streaming:
            self._set_status("busy", "正在执行…")
        else:
            self._set_status("ready", self.config.get("model_id", ""))

    def _flipped_notice(self, text: str, kind: str = "info"):
        notice = NoticeRow(text, kind)
        notice.apply_palette(self.palette_map)
        self.flow.add_item(notice)

    # ------------------------------------------------------------------ composer
    def _send(self):
        if self._streaming:
            return
        text = self.composer.input.toPlainText().strip()
        if not text and not self._attachments:
            return
        if self._attachments and not self.config.get("supports_images"):
            self._flipped_notice("当前配置未启用图片输入，请先在设置中确认模型支持视觉。")
            return
        if not self._consent():
            return
        images = list(self._attachments)
        bubble = UserBubble(text or "（图片）", [image["pixmap"] for image in images])
        bubble.apply_palette(self.palette_map)
        self.flow.add_item(bubble)
        self.flow.show_welcome()
        self._assistant = None
        self.composer.clear_input()
        self._clear_attachments()
        self._streaming = True
        self.composer.set_busy(True)
        if not self._ensure_started():
            if self.service.running and self._status_state != "error":
                self._pending_prompt = (text or "Please analyze the attached image.", images)
            return
        self._dispatch_prompt(text or "Please analyze the attached image.", images)

    def _dispatch_prompt(self, text: str, images: list[dict]):
        payload = [{"mimeType": image["mimeType"], "data": image["data"]} for image in images]
        self.service.prompt(text, payload)
        self._set_status("busy", "生成中…")

    def _quick_prompt(self, text: str, capture_viewport: bool):
        if self._streaming:
            return
        if capture_viewport:
            self._capture_viewport()
        self.composer.input.setPlainText(text)
        self._send()

    def _consent(self) -> bool:
        if str(SETTINGS.value("consent_given", "false")).lower() == "true":
            return True
        result = QtWidgets.QMessageBox.question(
            self, "发送数据提示",
            "发送后，文字、附加图片以及工具返回的结构化场景数据会发往所配置的 API。\n"
            "本地 JSONL 会话保存在本机用户数据目录。是否继续？",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No)
        if result != QtWidgets.QMessageBox.Yes:
            return False
        SETTINGS.setValue("consent_given", "true")
        return True

    def _cancel(self):
        self.service.cancel()
        self.host.cancel_all()
        for card in list(self._approvals.values()):
            card.mark_cancelled()
        self._approvals.clear()
        self._pending_prompt = None
        self.composer.set_busy(False)

    # ------------------------------------------------------------------ attachments
    def _attach_pixmap(self, pixmap: QtGui.QPixmap, mime: str, data: str, name: str, size: int) -> bool:
        if len(self._attachments) >= MAX_IMAGES:
            self._flipped_notice(f"最多附加 {MAX_IMAGES} 张图片")
            return False
        total = sum(image.get("size", 0) for image in self._attachments)
        if size > MAX_IMAGE_BYTES:
            self._flipped_notice(f"图片过大（上限 4 MiB）：{name}")
            return False
        if total + size > MAX_TOTAL_IMAGE_BYTES:
            self._flipped_notice("图片总量超过 16 MiB，请先移除部分图片")
            return False
        self._attachments.append({"pixmap": pixmap, "mimeType": mime, "data": data,
                                  "name": name, "size": size})
        self.composer.set_attachments([image["pixmap"] for image in self._attachments])
        return True

    def _add_qimage(self, image: QtGui.QImage):
        if image.isNull():
            return
        buffer = QtCore.QBuffer()
        buffer.open(QtCore.QIODevice.WriteOnly)
        image.save(buffer, "PNG")
        raw = bytes(buffer.data())
        self._attach_pixmap(QtGui.QPixmap.fromImage(image), "image/png",
                            base64.b64encode(raw).decode("ascii"), "paste.png", len(raw))

    def _add_files(self, paths: list[str]):
        for path in paths or []:
            try:
                size = os.path.getsize(path)
                raw = Path(path).read_bytes()
                suffix = Path(path).suffix.lower()
                mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
                        ".gif": "image/gif"}.get(suffix, "image/png")
                pixmap = QtGui.QPixmap(path)
                if pixmap.isNull():
                    continue
                self._attach_pixmap(pixmap, mime, base64.b64encode(raw).decode("ascii"),
                                    os.path.basename(path), size)
            except OSError:
                continue

    def _pick_images(self):
        paths, _ = QtWidgets.QFileDialog.getOpenFileNames(
            self, "附加图片", "", "Images (*.png *.jpg *.jpeg *.webp *.gif)")
        self._add_files(paths)

    def _capture_viewport(self):
        canvas = self.grid.active
        pixmap = canvas.grab()
        if pixmap.isNull():
            self._flipped_notice("当前视口还没有可抓取的画面")
            return
        buffer = QtCore.QBuffer()
        buffer.open(QtCore.QIODevice.WriteOnly)
        pixmap.save(buffer, "PNG")
        raw = bytes(buffer.data())
        self._attach_pixmap(pixmap, "image/png", base64.b64encode(raw).decode("ascii"),
                            "viewport.png", len(raw))
        self._flipped_notice("已附上当前视口画面")

    def _remove_attachment(self, index: int):
        if 0 <= index < len(self._attachments):
            self._attachments.pop(index)
            self.composer.set_attachments([image["pixmap"] for image in self._attachments])

    def _clear_attachments(self):
        self._attachments.clear()
        self.composer.set_attachments([])

    # ------------------------------------------------------------------ sessions
    def _refresh_history(self):
        self.history.set_sessions(list_sessions(), self.service.session_path)

    def _show_history(self):
        self._refresh_history()
        self.history.popup_at(self.header.btn_history)

    def _new_session(self):
        if self._streaming:
            return
        self.service.new_session()
        self._needs_restart = False
        self._pending_prompt = None
        self._recorded.clear()
        self._assistant = None
        self._running_pills.clear()
        self._approvals.clear()
        self.flow.clear_messages()
        self.flow.show_welcome()
        self._set_status("idle", "新会话")
        self._refresh_history()

    def _open_session(self, path: str):
        if self._streaming:
            return
        self.flow.clear_messages()
        self._recorded.clear()
        self._assistant = None
        for message in load_session_messages(path):
            if message["role"] == "user":
                text = message["text"] or "（图片）"
                bubble = UserBubble(text)
                bubble.apply_palette(self.palette_map)
                self.flow.add_item(bubble)
            else:
                bubble = AssistantMessage(message["text"])
                bubble.apply_palette(self.palette_map)
                self.flow.add_item(bubble)
                bubble.flush()
        message = NoticeRow(f"已载入历史会话：{Path(path).name}", "info")
        message.apply_palette(self.palette_map)
        self.flow.add_item(message)
        self._set_status("connecting", "正在恢复会话…")
        self.service.open_session(path, self.config)
        self._needs_restart = False
        self._refresh_history()

    def _delete_session(self, path: str):
        if QtWidgets.QMessageBox.question(
                self, "删除会话", f"永久删除本地 JSONL 会话？\n{path}",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                QtWidgets.QMessageBox.No) != QtWidgets.QMessageBox.Yes:
            return
        if self.service.session_path and Path(path) == Path(self.service.session_path):
            self.service.new_session()
            self.flow.clear_messages()
            self.flow.show_welcome()
        delete_session(path)
        self._refresh_history()

    # ------------------------------------------------------------------ settings
    def _open_settings(self):
        dialog = AgentSettingsDialog(self.config, self)
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        old = self.config
        self.config = dict(dialog.config)
        self._set_status(self._status_state, self._status_text)
        if self.config != old and self.service.running:
            self._needs_restart = True
            self.service.stop()
            self._set_status("idle", "配置已更新")

    # ------------------------------------------------------------------ recipes
    def _save_recipe(self):
        if not self._recorded:
            self._flipped_notice("本次会话还没有已确认并成功执行的场景操作。")
            return
        name, ok = QtWidgets.QInputDialog.getText(self, "保存操作脚本", "脚本名称:")
        if not ok or not name.strip():
            return
        steps_text = "\n".join(
            f"{i + 1}. {step['tool']}  {step['arguments']}" for i, step in enumerate(self._recorded))
        if QtWidgets.QMessageBox.question(
                self, "确认脚本内容",
                f"将保存以下 {len(self._recorded)} 步受限操作（不是 Python 源码）：\n\n{steps_text[:1200]}",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No) != QtWidgets.QMessageBox.Yes:
            return
        try:
            path = save_recipe(name, self._recorded)
        except (RecipeError, OSError) as exc:
            self._flipped_notice(f"保存脚本失败：{exc}")
            return
        self._flipped_notice(f"脚本已保存：{path}")

    def _run_recipe(self):
        directory = recipe_dir()
        directory.mkdir(parents=True, exist_ok=True)
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "运行常用操作脚本", str(directory), "OVITO recipes (*.ovrecipe.json)")
        if not path:
            return
        try:
            recipe = load_recipe(path)
        except RecipeError as exc:
            self._flipped_notice(f"脚本无效：{exc}")
            return
        steps_text = "\n".join(
            f"{i + 1}. {step['tool']}  {step['arguments']}" for i, step in enumerate(recipe["steps"]))
        if QtWidgets.QMessageBox.question(
                self, "运行脚本",
                f"脚本「{recipe['name']}」包含 {len(recipe['steps'])} 步操作：\n\n{steps_text[:1600]}\n\n"
                "执行前请确认当前 Display 管线与帧是目标对象。",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                QtWidgets.QMessageBox.No) != QtWidgets.QMessageBox.Yes:
            return
        ok = 0
        for index, step in enumerate(recipe["steps"], 1):
            try:
                self.host._execute(step["tool"], step["arguments"])
                ok += 1
                self._flipped_notice(f"✓ 脚本步骤 {index}: {step['tool']}")
            except Exception as exc:  # noqa: BLE001
                self._flipped_notice(f"⚠ 脚本步骤 {index} 失败: {exc}")
                break
        self._set_status("ready", self.config.get("model_id", ""), f"脚本完成 {ok}/{len(recipe['steps'])}")

    # ------------------------------------------------------------------ lifecycle
    def shutdown(self):
        for card in list(self._approvals.values()):
            card.mark_cancelled()
        self._approvals.clear()
        self.host.cancel_all()
        self.service.stop()

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)
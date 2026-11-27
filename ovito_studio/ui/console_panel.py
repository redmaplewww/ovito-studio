"""Embedded Python console operating on the live OVITO scene."""
from __future__ import annotations

import contextlib
import io
import traceback

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

import ovito


class ConsolePanel(QtWidgets.QWidget):
    executed = QtCore.Signal()

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self._history = []
        self._hist_index = 0

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        hint = QtWidgets.QLabel("命名空间已注入: ovito, scene, pipeline, data, np, session")
        hint.setObjectName("panelHint")
        lay.addWidget(hint)

        self.output = QtWidgets.QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(QtGui.QFont("Consolas", 10))
        lay.addWidget(self.output, 1)

        row = QtWidgets.QHBoxLayout()
        self.prompt = QtWidgets.QLabel("▸")
        self.prompt.setStyleSheet("color:#5c9cff;font-weight:bold;")
        self.input = QtWidgets.QLineEdit()
        self.input.setPlaceholderText("输入 Python 表达式 / 语句，回车执行")
        self.input.returnPressed.connect(self._run_line)
        self.input.installEventFilter(self)
        row.addWidget(self.prompt)
        row.addWidget(self.input, 1)
        btn = QtWidgets.QPushButton("脚本…")
        btn.clicked.connect(self._open_script)
        row.addWidget(btn)
        lay.addLayout(row)

        self._append("OVITO Studio Python 控制台 — 试试：pipeline.modifiers.append(ovito.modifiers.SliceModifier())", "#78828f")

    # ------------------------------------------------------------------
    def eventFilter(self, obj, event):
        if obj is self.input and event.type() == QtCore.QEvent.KeyPress:
            if event.key() == QtCore.Qt.Key_Up:
                if self._history:
                    self._hist_index = max(0, self._hist_index - 1)
                    self.input.setText(self._history[self._hist_index])
                return True
            if event.key() == QtCore.Qt.Key_Down:
                if self._history:
                    self._hist_index = min(len(self._history) - 1, self._hist_index + 1)
                    self.input.setText(self._history[self._hist_index])
                return True
        return super().eventFilter(obj, event)

    def _namespace(self):
        try:
            data = self.session.compute()
        except Exception:
            data = None
        return {
            "ovito": ovito,
            "scene": self.session.scene,
            "pipeline": self.session.current,
            "pipelines": self.session.pipelines,
            "data": data,
            "np": np,
            "session": self.session,
        }

    def _append(self, text: str, color: str = "#c9d1d9"):
        for line in str(text).splitlines() or [""]:
            self.output.appendHtml(f'<span style="color:{color};white-space:pre-wrap">{self._escape(line)}</span>')

    @staticmethod
    def _escape(s: str) -> str:
        return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    def _run_line(self):
        code = self.input.text().strip()
        if not code:
            return
        self._history.append(code)
        self._hist_index = len(self._history)
        self.input.clear()
        self.output.appendHtml(f'<span style="color:#5c9cff">▸ {self._escape(code)}</span>')
        self._exec(code)

    def _exec(self, code: str):
        ns = self._namespace()
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                try:
                    result = eval(code, ns)
                    if result is not None:
                        print(repr(result))
                except SyntaxError:
                    exec(code, ns)
        except Exception:
            self._append(traceback.format_exc(), "#f2777a")
        else:
            out = buf.getvalue()
            if out:
                self._append(out.rstrip())
        finally:
            self.session.invalidate()
            self.executed.emit()

    def _open_script(self):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("执行 Python 脚本")
        dlg.resize(720, 520)
        lay = QtWidgets.QVBoxLayout(dlg)
        editor = QtWidgets.QPlainTextEdit()
        editor.setFont(QtGui.QFont("Consolas", 10))
        editor.setPlainText(
            "# 可用: ovito, scene, pipeline, data, np\n"
            "# 示例: 给当前管线加一个切片\n"
            "# pipeline.modifiers.append(ovito.modifiers.SliceModifier(distance=2.0))\n"
        )
        lay.addWidget(editor, 1)
        row = QtWidgets.QHBoxLayout()
        row.addStretch(1)
        cancel = QtWidgets.QPushButton("取消")
        cancel.clicked.connect(dlg.reject)
        run = QtWidgets.QPushButton("执行")
        run.setObjectName("primary")
        row.addWidget(cancel)
        row.addWidget(run)
        lay.addLayout(row)

        def do_run():
            self._exec(editor.toPlainText())
            dlg.accept()
        run.clicked.connect(do_run)
        dlg.exec()
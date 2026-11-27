"""Left-hand pipeline panel: scene pipelines, modifier stack and stack operations."""
from __future__ import annotations

import os

from PySide6 import QtCore, QtGui, QtWidgets


class PipelinePanel(QtWidgets.QWidget):
    add_requested = QtCore.Signal()

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self._building = False
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        hint = QtWidgets.QLabel("数据管线")
        hint.setObjectName("panelHint")
        lay.addWidget(hint)

        self.tree = QtWidgets.QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setAnimated(True)
        self.tree.setUniformRowHeights(True)
        self.tree.itemSelectionChanged.connect(self._on_select)
        self.tree.itemChanged.connect(self._on_item_changed)
        self.tree.itemDoubleClicked.connect(self._on_double_click)
        lay.addWidget(self.tree, 1)

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)
        self.btn_add = self._button("＋", "添加修改器", self.add_requested.emit)
        self.btn_del = self._button("−", "删除选中的修改器", self._delete)
        self.btn_up = self._button("↑", "上移（更早执行）", lambda: self._move(-1))
        self.btn_down = self._button("↓", "下移（更晚执行）", lambda: self._move(1))
        self.btn_dup = self._button("⧉", "复制修改器", self.session.duplicate_modifier)
        for b in (self.btn_add, self.btn_del, self.btn_up, self.btn_down, self.btn_dup):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

        self.session.pipelines_changed.connect(self.rebuild)
        self.session.selection_changed.connect(self._sync_selection)
        self.session.data_changed.connect(self._refresh_error_badges)
        self.rebuild()

    def _button(self, text, tip, slot):
        b = QtWidgets.QPushButton(text)
        b.setToolTip(tip)
        b.setFixedSize(28, 26)
        b.clicked.connect(slot)
        return b

    # ------------------------------------------------------------------
    def rebuild(self):
        self._building = True
        try:
            self.tree.clear()
            for i, pipe in enumerate(self.session.pipelines):
                name = self._pipe_name(pipe, i)
                root = QtWidgets.QTreeWidgetItem([f"▣ {name}"])
                root.setData(0, QtCore.Qt.UserRole, ("pipe", pipe, None))
                root.setToolTip(0, self._pipe_tooltip(pipe))
                root.setExpanded(True)
                self.tree.addTopLevelItem(root)

                src = QtWidgets.QTreeWidgetItem(["◈ 数据源"])
                src.setData(0, QtCore.Qt.UserRole, ("pipe", pipe, None))
                src.setForeground(0, QtGui.QBrush(QtGui.QColor("#78828f")))
                root.addChild(src)

                for j, mod in enumerate(pipe.modifiers):
                    try:
                        title = mod.object_title
                    except Exception:
                        title = type(mod).__name__
                    item = QtWidgets.QTreeWidgetItem([f"◆ {title}"])
                    item.setData(0, QtCore.Qt.UserRole, ("mod", pipe, j))
                    item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
                    item.setCheckState(0, QtCore.Qt.Checked if getattr(mod, "enabled", True) else QtCore.Qt.Unchecked)
                    item.setToolTip(0, f"{type(mod).__name__}\n双击查看参数")
                    if not getattr(mod, "enabled", True):
                        item.setForeground(0, QtGui.QBrush(QtGui.QColor("#5c6572")))
                    root.addChild(item)
        finally:
            self._building = False
        self._sync_selection()
        self._refresh_error_badges()

    @staticmethod
    def _pipe_name(pipe, index: int) -> str:
        try:
            src = pipe.source
            path = getattr(src, "filepath", None) or getattr(src, "source_path", None)
            if path:
                return os.path.basename(str(path))
        except Exception:
            pass
        return f"Pipeline {index + 1}"

    @staticmethod
    def _pipe_tooltip(pipe) -> str:
        try:
            return f"帧数: {pipe.num_frames}\n修改器: {len(pipe.modifiers)}"
        except Exception:
            return ""

    def _refresh_error_badges(self):
        for i in range(self.tree.topLevelItemCount()):
            root = self.tree.topLevelItem(i)
            key = root.data(0, QtCore.Qt.UserRole)
            if not key:
                continue
            pipe = key[1]
            err = ""
            try:
                self.session.compute(pipe, self.session.frame)
            except Exception as exc:
                err = str(exc)
            if err:
                root.setText(0, f"⚠ {self._pipe_name(pipe, i)}")
                root.setForeground(0, QtGui.QBrush(QtGui.QColor("#f2777a")))
                root.setToolTip(0, err[:600])
            else:
                root.setText(0, f"▣ {self._pipe_name(pipe, i)}")
                root.setForeground(0, QtGui.QBrush(QtGui.QColor("#d7dae0")))
                root.setToolTip(0, self._pipe_tooltip(pipe))

    # ------------------------------------------------------------------
    def _on_select(self):
        if self._building:
            return
        items = self.tree.selectedItems()
        if not items:
            return
        kind, pipe, idx = items[0].data(0, QtCore.Qt.UserRole)
        self.session.set_current(pipe, idx if kind == "mod" else None)

    def _on_double_click(self, item, column):
        kind, pipe, idx = item.data(0, QtCore.Qt.UserRole)
        if kind == "pipe":
            self.session.set_current(pipe, None)
        else:
            self.session.set_current(pipe, idx)

    def _on_item_changed(self, item, column):
        if self._building:
            return
        key = item.data(0, QtCore.Qt.UserRole)
        if not key or key[0] != "mod":
            return
        _, pipe, idx = key
        try:
            mod = pipe.modifiers[idx]
            mod.enabled = item.checkState(0) == QtCore.Qt.Checked
        except Exception:
            return
        self.session.invalidate()

    def _sync_selection(self):
        pipe = self.session.current
        idx = self.session.current_modifier_index
        self._building = True
        try:
            self.tree.clearSelection()
            for i in range(self.tree.topLevelItemCount()):
                root = self.tree.topLevelItem(i)
                key = root.data(0, QtCore.Qt.UserRole)
                if not key or key[1] is not pipe:
                    continue
                if idx is None:
                    root.setSelected(True)
                    self.tree.setCurrentItem(root)
                else:
                    for j in range(root.childCount()):
                        child = root.child(j)
                        ck = child.data(0, QtCore.Qt.UserRole)
                        if ck and ck[0] == "mod" and ck[2] == idx:
                            child.setSelected(True)
                            self.tree.setCurrentItem(child)
                            break
        finally:
            self._building = False

    def _delete(self):
        self.session.remove_modifier()

    def _move(self, delta):
        self.session.move_modifier(delta)
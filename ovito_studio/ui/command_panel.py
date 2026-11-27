"""OVITO-style command panel: Add modification + pipeline tree + parameters."""
from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

import ovito.modifiers as M

from ..core.registry import CATEGORY_ORDER, MODIFIER_META
from .library_panel import _title
from .param_editor import ParamEditor

GROUP_BLUE = QtGui.QColor("#2b6cb0")

# OVITO visual-element object titles are English; show Chinese names in the tree.
VIS_TITLE_ZH = {
    "Particles": "粒子",
    "Simulation Cell": "模拟盒子",
    "Surface Mesh": "表面网格",
    "Voxel Grid": "体素网格",
    "Dislocation lines": "位错线",
    "Dislocation Lines": "位错线",
    "Coordinate Tripod": "坐标三脚架",
}


class ModifierPopup(QtWidgets.QFrame):
    """Scrollable, searchable modifier list — OVITO's Add-modification dropdown."""

    modifier_chosen = QtCore.Signal(type)

    def __init__(self, parent=None):
        super().__init__(parent, QtCore.Qt.Popup | QtCore.Qt.FramelessWindowHint)
        self.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.setStyleSheet(
            "QFrame { background:#ffffff; border:1px solid #a0a0a0; }"
            "QLineEdit { border:1px solid #c0c0c0; border-radius:2px; padding:3px 5px; }"
        )
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(3)
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("Search modifications…")
        self.search.setClearButtonEnabled(True)
        lay.addWidget(self.search)
        self.list = QtWidgets.QListWidget()
        self.list.setUniformItemSizes(False)
        self.list.setSpacing(0)
        lay.addWidget(self.list, 1)
        self._build()
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._activate_first)
        self.search.installEventFilter(self)
        self.list.itemClicked.connect(self._activate)
        self.list.itemActivated.connect(self._activate)

    def _build(self):
        by_cat = {}
        for name, (cat, desc) in MODIFIER_META.items():
            if isinstance(getattr(M, name), type):
                by_cat.setdefault(cat, []).append(name)
        self._headers = []
        for cat in CATEGORY_ORDER:
            entries = by_cat.get(cat, [])
            if not entries:
                continue
            head = QtWidgets.QListWidgetItem(f"  {cat}")
            head.setFlags(QtCore.Qt.NoItemFlags)
            head.setBackground(QtGui.QBrush(QtGui.QColor("#e3e3e3")))
            head.setForeground(QtGui.QBrush(QtGui.QColor("#2b6cb0")))
            font = head.font()
            font.setBold(True)
            head.setFont(font)
            self.list.addItem(head)
            self._headers.append(head)
            for name in sorted(entries):
                cls = getattr(M, name)
                item = QtWidgets.QListWidgetItem(f"    {_title(cls)}")
                item.setData(QtCore.Qt.UserRole, cls)
                item.setToolTip(MODIFIER_META[name][1])
                self.list.addItem(item)

    def _filter(self, text):
        q = text.strip().lower()
        headers = []
        current = None
        for i in range(self.list.count()):
            item = self.list.item(i)
            cls = item.data(QtCore.Qt.UserRole)
            if cls is None:
                current = [item, False]
                headers.append(current)
                continue
            keep = (not q) or (q in item.text().lower()) or (q in (item.toolTip() or "").lower())
            item.setHidden(not keep)
            if keep and current is not None:
                current[1] = True
        for head, vis in headers:
            head.setHidden(not vis)

    def eventFilter(self, obj, event):
        if obj is self.search and event.type() == QtCore.QEvent.KeyPress:
            if event.key() == QtCore.Qt.Key_Down:
                self.list.setFocus()
                for i in range(self.list.count()):
                    if not self.list.item(i).isHidden() and self.list.item(i).data(QtCore.Qt.UserRole):
                        self.list.setCurrentRow(i)
                        break
                return True
        return super().eventFilter(obj, event)

    def _activate_first(self):
        for i in range(self.list.count()):
            item = self.list.item(i)
            if not item.isHidden() and item.data(QtCore.Qt.UserRole):
                self._activate(item)
                return

    def _activate(self, item):
        cls = item.data(QtCore.Qt.UserRole)
        if cls is not None:
            self.modifier_chosen.emit(cls)
            self.close()

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_Escape:
            self.close()
        elif event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            self._activate(self.list.currentItem())
        else:
            self.search.setFocus()
            super().keyPressEvent(event)

    def popup_at(self, button):
        g = button.mapToGlobal(QtCore.QPoint(0, button.height()))
        screen = button.screen().availableGeometry()
        w = min(440, screen.width() - 16)
        h = min(480, max(200, screen.bottom() - g.y() - 8))
        self.setGeometry(g.x(), g.y(), w, h)
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self._filter("")
        self.show()
        self.search.setFocus()


class ModifierPicker(QtWidgets.QPushButton):
    """Button that opens :class:`ModifierPopup`."""

    modifier_chosen = QtCore.Signal(type)

    def __init__(self, parent=None):
        super().__init__("Add modification…   ▼", parent)
        self.setStyleSheet(
            "QPushButton { text-align: left; padding: 4px 8px; background: #ffffff;"
            " border: 1px solid #a8a8a8; border-radius: 2px; }"
            "QPushButton:hover { border-color: #4a90d9; }"
        )
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self._popup = ModifierPopup(self)
        self._popup.modifier_chosen.connect(self.modifier_chosen)
        self._catalog = self._popup
        self.clicked.connect(self.showPopup)

    def matching_modifiers(self, text):
        q = text.strip().lower()
        if not q:
            return []
        out, seen = [], set()
        for i in range(self._popup.list.count()):
            item = self._popup.list.item(i)
            cls = item.data(QtCore.Qt.UserRole)
            if cls is None:
                continue
            title = item.text().strip()
            if (q in title.lower() or q in (item.toolTip() or "").lower()) and title not in seen:
                seen.add(title)
                out.append((title, cls))
        return out

    def showPopup(self):
        self._popup.popup_at(self)


class CommandPanel(QtWidgets.QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self._building = False

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)

        # --- Add modification picker --------------------------------
        self.add_combo = ModifierPicker()
        self.add_combo.setToolTip("点击选择要添加的修改器（分组显示）")
        self.add_combo.modifier_chosen.connect(self.session.append_modifier)
        lay.addWidget(self.add_combo)

        # --- pipeline tree + side buttons ---------------------------
        split = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        top = QtWidgets.QWidget()
        tl = QtWidgets.QHBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(2)

        self.tree = QtWidgets.QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setUniformRowHeights(True)
        self.tree.itemSelectionChanged.connect(self._on_select)
        self.tree.itemChanged.connect(self._on_item_changed)
        self.tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._open_context_menu)
        tl.addWidget(self.tree, 1)

        side = QtWidgets.QWidget()
        sl = QtWidgets.QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(2)
        st = self.style()
        self.btn_del = self._side_button(st.standardIcon(QtWidgets.QStyle.SP_TrashIcon), "删除", self.session.remove_modifier)
        self.btn_up = self._side_button(st.standardIcon(QtWidgets.QStyle.SP_ArrowUp), "上移", lambda: self.session.move_modifier(-1))
        self.btn_down = self._side_button(st.standardIcon(QtWidgets.QStyle.SP_ArrowDown), "下移", lambda: self.session.move_modifier(1))
        self.btn_dup = self._side_button(st.standardIcon(QtWidgets.QStyle.SP_FileDialogNewFolder), "复制", self.session.duplicate_modifier)
        for b in (self.btn_del, self.btn_up, self.btn_down, self.btn_dup):
            sl.addWidget(b)
        sl.addStretch(1)
        tl.addWidget(side)
        split.addWidget(top)

        self.editor = ParamEditor()
        split.addWidget(self.editor)
        split.setSizes([280, 420])
        lay.addWidget(split, 1)

        self.editor.changed.connect(self._on_param_changed)
        self.session.pipelines_changed.connect(self.rebuild)
        self.session.selection_changed.connect(self._sync_selection)
        self._err_timer = QtCore.QTimer(self)
        self._err_timer.setSingleShot(True)
        self._err_timer.setInterval(150)
        self._err_timer.timeout.connect(self._do_refresh_errors)
        self.session.data_changed.connect(self._refresh_errors)
        self.rebuild()

    # ------------------------------------------------------------------
    def _side_button(self, icon, tip, slot):
        b = QtWidgets.QToolButton()
        b.setIcon(icon)
        b.setToolTip(tip)
        b.setFixedSize(24, 24)
        b.setAutoRaise(True)
        b.clicked.connect(slot)
        return b

    def _open_context_menu(self, pos):
        item = self.tree.itemAt(pos)
        if item is None:
            return
        key = item.data(0, QtCore.Qt.UserRole)
        if not key:
            return
        kind, pipe, idx = key
        menu = QtWidgets.QMenu(self.tree)
        if kind == "mod":
            self.session.set_current(pipe, idx)
            mod = pipe.modifiers[idx]
            act = menu.addAction("禁用" if getattr(mod, "enabled", True) else "启用")
            act.triggered.connect(lambda: item.setCheckState(
                0, QtCore.Qt.Unchecked if getattr(mod, "enabled", True) else QtCore.Qt.Checked))
            menu.addSeparator()
            menu.addAction("复制", self.session.duplicate_modifier)
            menu.addAction("删除", self.session.remove_modifier)
            menu.addSeparator()
            menu.addAction("上移", lambda: self.session.move_modifier(-1))
            menu.addAction("下移", lambda: self.session.move_modifier(1))
        elif kind == "pipe":
            self.session.set_current(pipe, None)
            menu.addAction("添加 modification…", self.add_combo.showPopup)
        if not menu.isEmpty():
            menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _on_param_changed(self):
        self.session.invalidate()

    # ------------------------------------------------------------------
    def rebuild(self):
        self._building = True
        try:
            self.tree.clear()
            pipes = self.session.pipelines
            multi = len(pipes) > 1
            for i, pipe in enumerate(pipes):
                if multi:
                    root = QtWidgets.QTreeWidgetItem([self._pipe_name(pipe, i)])
                    root.setData(0, QtCore.Qt.UserRole, ("pipe", pipe, None))
                    root.setToolTip(0, "数据管线 — 点击显示数据源设置")
                    self.tree.addTopLevelItem(root)
                    root.setExpanded(True)

                def add(item):
                    if multi:
                        root.addChild(item)
                    else:
                        self.tree.addTopLevelItem(item)

                # Visual elements
                vis_root, vis_label = self._group_item("可视元素")
                add(vis_root)
                self.tree.setItemWidget(vis_root, 0, vis_label)
                for j, vis in enumerate(getattr(pipe, "vis_elements", [])):
                    title = getattr(vis, "object_title", type(vis).__name__)
                    if title.lower().startswith(("particles", "simulation")):
                        item = QtWidgets.QTreeWidgetItem([VIS_TITLE_ZH.get(title, title)])
                        item.setData(0, QtCore.Qt.UserRole, ("vis", pipe, j))
                        item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
                        item.setCheckState(0, QtCore.Qt.Checked if getattr(vis, "enabled", True) else QtCore.Qt.Unchecked)
                        vis_root.addChild(item)
                vis_root.setExpanded(True)

                # Data source
                src_root, src_label = self._group_item("数据源")
                add(src_root)
                self.tree.setItemWidget(src_root, 0, src_label)
                src = QtWidgets.QTreeWidgetItem([self._pipe_name(pipe, i)])
                src.setData(0, QtCore.Qt.UserRole, ("pipe", pipe, None))
                src_root.addChild(src)
                src_root.setExpanded(True)

                # Modification stack (OVITO keeps these after the source)
                for k, mod in enumerate(pipe.modifiers):
                    try:
                        title = mod.object_title
                    except Exception:
                        title = type(mod).__name__
                    item = QtWidgets.QTreeWidgetItem([title])
                    item.setData(0, QtCore.Qt.UserRole, ("mod", pipe, k))
                    item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
                    item.setCheckState(0, QtCore.Qt.Checked if getattr(mod, "enabled", True) else QtCore.Qt.Unchecked)
                    item.setToolTip(0, type(mod).__name__)
                    add(item)
        finally:
            self._building = False
        self._refresh_errors()
        self._sync_selection()

    def _walk(self):
        stack = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while stack:
            item = stack.pop(0)
            yield item
            stack[0:0] = [item.child(j) for j in range(item.childCount())]

    def _pipe_name(self, pipe, index):
        try:
            return self.session.pipeline_label(pipe)
        except Exception:
            return f"管线 {index + 1}"

    def _group_item(self, text):
        item = QtWidgets.QTreeWidgetItem([""])
        item.setFlags(QtCore.Qt.ItemIsEnabled)
        item.setSizeHint(0, QtCore.QSize(0, 22))
        label = QtWidgets.QLabel(text)
        label.setStyleSheet("background:#e3e3e3;color:#2b6cb0;padding:2px 4px;font-weight:600;")
        return item, label

    # ------------------------------------------------------------------
    def _on_select(self):
        if self._building:
            return
        items = self.tree.selectedItems()
        if not items:
            return
        key = items[0].data(0, QtCore.Qt.UserRole)
        if not key:
            return
        kind, pipe, idx = key
        if kind == "mod":
            if not (self.session.current is pipe and self.session.current_modifier_index == idx):
                self.session.set_current(pipe, idx)
            mod = pipe.modifiers[idx]
            self.editor.set_object(mod, context={"properties": self.session.property_names()})
        elif kind == "vis":
            if not (self.session.current is pipe and self.session.current_modifier_index is None):
                self.session.set_current(pipe, None)
            vis = pipe.vis_elements[idx]
            self.editor.set_object(vis, subtitle=f"{type(vis).__name__} · 可视元素")
        else:
            if not (self.session.current is pipe and self.session.current_modifier_index is None):
                self.session.set_current(pipe, None)
            self._show_source(pipe)

    def _show_source(self, pipe):
        import os
        path = self.session.pipeline_path(pipe)
        n = self.session.num_frames(pipe)
        timestep = self.session.frame
        try:
            data = self.session.compute(pipe)
            timestep = data.attributes.get("Timestep", timestep)
        except Exception:
            pass
        rows = [
            ("当前文件", os.path.basename(path) if path else "—"),
            ("目录", os.path.dirname(path) if path else "—"),
            ("帧数", n),
            ("当前帧", f"时间步 {timestep}"),
            ("显示帧", f"第 {self.session.frame + 1} 帧，共 {n} 帧"),
            ("播放比例", "1 / 1"),
            ("修改器数", len(pipe.modifiers)),
        ]
        self.editor.show_info("外部文件", "", rows)

    def _on_item_changed(self, item, column):
        if self._building:
            return
        key = item.data(0, QtCore.Qt.UserRole)
        if not key:
            return
        kind, pipe, idx = key
        checked = item.checkState(0) == QtCore.Qt.Checked
        try:
            if kind == "mod":
                pipe.modifiers[idx].enabled = checked
            elif kind == "vis":
                pipe.vis_elements[idx].enabled = checked
        except Exception:
            return
        self.session.invalidate()

    def _sync_selection(self):
        pipe = self.session.current
        idx = self.session.current_modifier_index
        self._building = True
        try:
            self.tree.clearSelection()
            if pipe is None:
                return
            target = None
            for item in self._walk():
                key = item.data(0, QtCore.Qt.UserRole)
                if not key:
                    continue
                if key[0] == "mod" and key[1] is pipe and key[2] == idx:
                    target = item
                    break
                if idx is None and key[0] == "pipe" and key[1] is pipe:
                    target = item
                    break
            if target is not None:
                target.setSelected(True)
                self.tree.setCurrentItem(target)
        finally:
            self._building = False
        if self.tree.selectedItems():
            self._on_select()

    def _refresh_errors(self):
        self._err_timer.start()

    def _do_refresh_errors(self):
        items = []
        for item in self._walk():
            key = item.data(0, QtCore.Qt.UserRole)
            if key and key[0] == "mod":
                items.append((item, key[1]))
                item.setText(0, item.text(0).rstrip(" ⚠"))
        errored = set()
        for pipe in {id(p): p for _, p in items}.values():
            try:
                self.session.compute(pipe, self.session.frame)
            except Exception:
                errored.add(id(pipe))
        last = {}
        for item, pipe in items:
            if id(pipe) in errored:
                last[id(pipe)] = item
        for item in last.values():
            item.setText(0, item.text(0) + "  ⚠")
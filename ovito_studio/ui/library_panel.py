"""Searchable modifier catalogue, grouped by OVITO-like categories."""
from __future__ import annotations

import warnings
from PySide6 import QtCore, QtGui, QtWidgets

import ovito.modifiers as M

from ..core.registry import CATEGORY_KEYWORDS, CATEGORY_ORDER, MODIFIER_META


def _title(cls) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return cls().object_title
        except Exception:
            return cls.__name__


class LibraryPanel(QtWidgets.QWidget):
    modifier_chosen = QtCore.Signal(type)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("搜索修改器（中文 / English）…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        lay.addWidget(self.search)

        self.tree = QtWidgets.QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setUniformRowHeights(True)
        self.tree.itemDoubleClicked.connect(self._on_double_click)
        lay.addWidget(self.tree, 1)

        self.btn = QtWidgets.QPushButton("添加到当前管线")
        self.btn.setObjectName("primary")
        self.btn.clicked.connect(self._add_selected)
        lay.addWidget(self.btn)

        self._build()

    # ------------------------------------------------------------------
    def _classes(self):
        out = {}
        for name, (cat, desc) in MODIFIER_META.items():
            cls = getattr(M, name, None)
            if isinstance(cls, type):
                out[name] = (cat, desc, cls)
        for name in dir(M):
            cls = getattr(M, name)
            if isinstance(cls, type) and name.endswith("Modifier") and name not in out:
                out[name] = ("其他", "扩展修改器", cls)
        return out

    def _build(self):
        self.tree.clear()
        groups = {c: [] for c in CATEGORY_ORDER}
        for name, (cat, desc, cls) in sorted(self._classes().items()):
            title = _title(cls)
            groups.setdefault(cat, []).append((title, name, desc, cls))
        for cat in CATEGORY_ORDER:
            entries = groups.get(cat) or []
            if not entries:
                continue
            root = QtWidgets.QTreeWidgetItem([f"{cat}  ({len(entries)})"])
            root.setFlags(QtCore.Qt.ItemIsEnabled)
            font = root.font(0)
            font.setBold(True)
            root.setFont(0, font)
            root.setForeground(0, QtGui.QBrush(QtGui.QColor("#8f99a8")))
            self.tree.addTopLevelItem(root)
            for title, name, desc, cls in entries:
                item = QtWidgets.QTreeWidgetItem([title])
                item.setData(0, QtCore.Qt.UserRole, (cls, name, desc, title))
                doc = (cls.__doc__ or "").strip()
                item.setToolTip(0, f"{name}\n{desc}\n\n{doc[:500]}")
                root.addChild(item)
            root.setExpanded(cat in ("结构识别", "力学与缺陷", "统计与关联"))

    # ------------------------------------------------------------------
    def _filter(self, text: str):
        q = text.strip().lower()
        if not q:
            self._build()
            return
        self.tree.clear()
        for name, (cat, desc, cls) in sorted(self._classes().items()):
            title = _title(cls)
            hay = f"{name} {title} {desc} {cat} {CATEGORY_KEYWORDS.get(cat, '')}".lower()
            if q not in hay:
                continue
            item = QtWidgets.QTreeWidgetItem([f"{title}   ·   {desc}"])
            item.setData(0, QtCore.Qt.UserRole, (cls, name, desc, title))
            item.setToolTip(0, f"{name}\n{desc}")
            self.tree.addTopLevelItem(item)

    def _selected_class(self):
        items = self.tree.selectedItems()
        if not items:
            return None
        data = items[0].data(0, QtCore.Qt.UserRole)
        return data[0] if data else None

    def _add_selected(self):
        cls = self._selected_class()
        if cls is not None:
            self.modifier_chosen.emit(cls)

    def _on_double_click(self, item, column):
        data = item.data(0, QtCore.Qt.UserRole)
        if data:
            self.modifier_chosen.emit(data[0])
"""Generic Qt editor generated from :mod:`ovito_studio.core.reflect` specs."""
from __future__ import annotations

from typing import Any, List, Optional

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from ..core.reflect import Param, apply_value, describe_object

_PROPERTY_NAMES = {
    "property", "type_property", "density", "integrand", "input_property",
    "output_property", "source_property", "property1", "property2",
    "x_property", "y_property", "color_property", "selection_property",
    "vector_property", "component",
}


def _is_color(value: Any) -> bool:
    return hasattr(value, "r") and hasattr(value, "g") and hasattr(value, "b")


def _color_of(value) -> QtGui.QColor:
    r = int(round(float(value.r) * 255)) if float(value.r) <= 1.0 else int(value.r)
    g = int(round(float(value.g) * 255)) if float(value.g) <= 1.0 else int(value.g)
    b = int(round(float(value.b) * 255)) if float(value.b) <= 1.0 else int(value.b)
    a = 255
    try:
        av = float(value.a)
        a = int(round(av * 255)) if av <= 1.0 else int(av)
    except Exception:
        pass
    return QtGui.QColor(r, g, b, a)


def _make_color(qc: QtGui.QColor, like):
    try:
        return type(like)(qc.redF(), qc.greenF(), qc.blueF(), qc.alphaF())
    except Exception:
        try:
            return type(like)(qc.redF(), qc.greenF(), qc.blueF())
        except Exception:
            return (qc.redF(), qc.greenF(), qc.blueF())


class ParamEditor(QtWidgets.QWidget):
    """Renders every public property of an OVITO object as an editable form."""

    changed = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        self.header = QtWidgets.QFrame()
        self.header.setStyleSheet("background:#808080;")
        hl = QtWidgets.QHBoxLayout(self.header)
        hl.setContentsMargins(8, 5, 6, 5)
        hl.setSpacing(4)
        text_col = QtWidgets.QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        self.title_label = QtWidgets.QLabel("—")
        self.title_label.setStyleSheet("color:#ffffff;font-weight:700;background:transparent;")
        self.sub_label = QtWidgets.QLabel("")
        self.sub_label.setStyleSheet("color:#e8e8e8;background:transparent;")
        self.sub_label.setWordWrap(True)
        text_col.addWidget(self.title_label)
        text_col.addWidget(self.sub_label)
        hl.addLayout(text_col, 1)
        self.help_btn = QtWidgets.QToolButton()
        self.help_btn.setText("?")
        self.help_btn.setFixedSize(18, 18)
        self.help_btn.setStyleSheet("background:#4e9a4e;color:white;border:1px solid #3a7a3a;font-weight:700;")
        self.help_btn.setToolTip("Help")
        self.help_btn.clicked.connect(self._show_help)
        hl.addWidget(self.help_btn, 0, QtCore.Qt.AlignTop)
        outer.addWidget(self.header)

        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.host = QtWidgets.QWidget()
        self.form = QtWidgets.QVBoxLayout(self.host)
        self.form.setContentsMargins(2, 2, 16, 12)
        self.form.setSpacing(8)
        self.scroll.setWidget(self.host)
        outer.addWidget(self.scroll, 1)

        self._obj = None
        self._context = {}
        self._rows: List[Any] = []

    # ------------------------------------------------------------------
    def clear(self):
        while self.form.count():
            item = self.form.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._rows.clear()

    def set_object(self, obj, context: Optional[dict] = None, title: Optional[str] = None,
                   subtitle: Optional[str] = None, doc: Optional[str] = None):
        self.clear()
        self._obj = obj
        self._context = context or {}
        if obj is None:
            self.title_label.setText("未选择")
            self.sub_label.setText("在左侧管线中选择一个修改器，或在修改器库中双击添加。")
            return
        self.title_label.setText(title or getattr(obj, "object_title", type(obj).__name__))
        sub = subtitle or type(obj).__name__
        if doc:
            sub = f"{sub}\n{doc.strip().splitlines()[0]}" if doc.strip() else sub
        self.sub_label.setText(sub)
        params = describe_object(obj, context=self._context)
        self._add_params(self.form, params)
        self.form.addStretch(1)

    def _show_help(self):
        obj = self._obj
        if obj is None:
            return
        doc = (type(obj).__doc__ or "").strip()
        QtWidgets.QMessageBox.information(self, type(obj).__name__, doc or "No documentation available.")

    def show_info(self, title: str, subtitle: str, rows):
        self.clear()
        self.title_label.setText(title)
        self.sub_label.setText(subtitle)
        box = QtWidgets.QFrame()
        grid = QtWidgets.QFormLayout(box)
        grid.setContentsMargins(8, 8, 8, 8)
        for k, v in rows:
            lab = QtWidgets.QLabel(str(k))
            lab.setStyleSheet("color:#8f99a8;")
            val = QtWidgets.QLabel(str(v))
            val.setWordWrap(True)
            grid.addRow(lab, val)
        self.form.addWidget(box)
        self.form.addStretch(1)

    def _add_params(self, layout: QtWidgets.QVBoxLayout, params: List[Param]):
        simple = [p for p in params if p.kind != "object"]
        nested = [p for p in params if p.kind == "object"]
        if simple:
            box = QtWidgets.QFrame()
            grid = QtWidgets.QFormLayout(box)
            grid.setContentsMargins(8, 8, 8, 8)
            grid.setSpacing(7)
            grid.setLabelAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
            grid.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
            grid.setRowWrapPolicy(QtWidgets.QFormLayout.WrapLongRows)
            for p in simple:
                row = self._make_row(p)
                if row is not None:
                    grid.addRow(row[0], row[1])
            layout.addWidget(box)
        for p in nested:
            group = QtWidgets.QGroupBox(p.name)
            gl = QtWidgets.QVBoxLayout(group)
            gl.setContentsMargins(8, 8, 8, 8)
            inner = QtWidgets.QFrame()
            grid = QtWidgets.QFormLayout(inner)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setSpacing(6)
            grid.setRowWrapPolicy(QtWidgets.QFormLayout.WrapLongRows)
            for child in p.children:
                row = self._make_row(child)
                if row is not None:
                    grid.addRow(row[0], row[1])
            gl.addWidget(inner)
            layout.addWidget(group)

    def _label(self, p: Param) -> QtWidgets.QLabel:
        name = p.name.replace("_", " ")
        lab = QtWidgets.QLabel(name)
        tip = p.summary or name
        if p.doc:
            tip = f"{tip}\n\n{p.doc}"
        if p.default is not None:
            tip += f"\n\n默认值: {self._fmt(p.default)}"
        lab.setToolTip(tip)
        return lab

    @staticmethod
    def _fmt(v: Any) -> str:
        if isinstance(v, np.ndarray):
            return np.array2string(v, precision=4, separator=", ")
        return str(v)

    def _make_row(self, p: Param):
        label = self._label(p)
        if p.kind == "bool":
            w = QtWidgets.QCheckBox()
            w.setChecked(bool(p.value))
            w.toggled.connect(lambda val, pp=p: self._commit(pp, val))
            return label, self._with_reset(w, p)
        if p.kind == "int":
            w = QtWidgets.QSpinBox()
            w.setRange(-2_147_483_647, 2_147_483_647)
            w.setValue(int(p.value))
            w.editingFinished.connect(lambda pp=p, ww=w: self._commit(pp, ww.value()))
            return label, self._with_reset(w, p)
        if p.kind == "float":
            w = QtWidgets.QDoubleSpinBox()
            w.setRange(-1e12, 1e12)
            w.setDecimals(6)
            w.setSingleStep(0.01 if abs(float(p.value)) < 10 else 0.1)
            w.setValue(float(p.value))
            w.editingFinished.connect(lambda pp=p, ww=w: self._commit(pp, ww.value()))
            return label, self._with_reset(w, p)
        if p.kind == "enum":
            w = QtWidgets.QComboBox()
            names = list(p.enum_members.keys())
            w.addItems(names)
            cur = getattr(p.value, "name", None)
            if cur in names:
                w.setCurrentIndex(names.index(cur))
            w.currentTextChanged.connect(
                lambda name, pp=p: self._commit(pp, pp.enum_members[name])
            )
            return label, self._with_reset(w, p)
        if p.kind == "str":
            if p.name in ("script", "expression", "source"):
                w = QtWidgets.QPlainTextEdit(str(p.value))
                w.setFont(QtGui.QFont("Consolas", 9))
                w.setMinimumHeight(110)
                timer = QtCore.QTimer(w)
                timer.setSingleShot(True)
                timer.setInterval(600)
                timer.timeout.connect(lambda pp=p, ww=w: self._commit(pp, ww.toPlainText()))
                w.textChanged.connect(timer.start)
                return label, self._with_reset(w, p)
            props = self._context.get("properties") or []
            if (p.name in _PROPERTY_NAMES or p.value in props) and props:
                w = QtWidgets.QComboBox()
                w.setEditable(True)
                w.addItems([""] + list(props))
                w.setCurrentText(str(p.value))
                w.currentTextChanged.connect(lambda text, pp=p: self._commit(pp, text))
            else:
                w = QtWidgets.QLineEdit(str(p.value))
                w.editingFinished.connect(lambda pp=p, ww=w: self._commit(pp, ww.text()))
            return label, self._with_reset(w, p)
        if p.kind in ("vec3", "vec3i"):
            w = QtWidgets.QWidget()
            hl = QtWidgets.QHBoxLayout(w)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(4)
            boxes = []
            for i in range(3):
                if p.kind == "vec3":
                    b = QtWidgets.QDoubleSpinBox()
                    b.setDecimals(6)
                    b.setRange(-1e12, 1e12)
                    b.setSingleStep(0.1)
                    b.setValue(float(p.value[i]))
                else:
                    b = QtWidgets.QSpinBox()
                    b.setRange(-2_147_483_647, 2_147_483_647)
                    b.setValue(int(p.value[i]))
                b.setMaximumWidth(110)
                b.editingFinished.connect(lambda pp=p, bs=boxes: self._commit_vec(pp, bs))
                boxes.append(b)
                hl.addWidget(b)
            return label, self._with_reset(w, p, boxes=boxes)
        if p.kind == "color" or _is_color(p.value):
            w = QtWidgets.QPushButton()
            w.setFixedHeight(24)
            qc = _color_of(p.value)
            w.setStyleSheet(f"background:{qc.name()}; border:1px solid #3a414d; border-radius:4px;")

            def pick(pp=p, btn=w):
                c = QtWidgets.QColorDialog.getColor(_color_of(pp.value), self, "选择颜色")
                if c.isValid():
                    btn.setStyleSheet(f"background:{c.name()}; border:1px solid #3a414d; border-radius:4px;")
                    self._commit(pp, _make_color(c, pp.value))
            w.clicked.connect(pick)
            return label, self._with_reset(w, p)
        # collections / readonly / matrices
        if p.kind == "collection":
            return label, self._readonly_label(str(p.value))
        if p.kind == "readonly":
            return label, self._readonly_label(self._fmt(p.value))
        return None

    @staticmethod
    def _readonly_label(text: str) -> QtWidgets.QLabel:
        shown = text if len(text) <= 80 else text[:77] + "…"
        w = QtWidgets.QLabel(shown)
        w.setWordWrap(True)
        w.setMinimumWidth(60)
        w.setMaximumWidth(250)
        w.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        w.setToolTip(text)
        w.setStyleSheet("color:#666666;")
        return w

    def _with_reset(self, widget: QtWidgets.QWidget, p: Param, boxes=None):
        if p.default is None:
            return widget
        host = QtWidgets.QWidget()
        hl = QtWidgets.QHBoxLayout(host)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(4)
        hl.addWidget(widget, 1)
        btn = QtWidgets.QToolButton()
        btn.setText("↺")
        btn.setToolTip(f"恢复默认值: {self._fmt(p.default)}")
        btn.setAutoRaise(True)
        btn.setFixedWidth(22)
        btn.clicked.connect(lambda _=False, pp=p, ww=widget, bb=boxes: self._reset(pp, ww, bb))
        hl.addWidget(btn)
        return host

    def _reset(self, p: Param, widget, boxes):
        val = p.default
        try:
            if boxes is not None and isinstance(widget, QtWidgets.QWidget) and not isinstance(widget, QtWidgets.QPushButton):
                for b, v in zip(boxes, np.asarray(val).ravel()):
                    b.setValue(v)
        except Exception:
            pass
        self._commit(p, val)
        if isinstance(widget, QtWidgets.QPlainTextEdit) and isinstance(val, str):
            widget.setPlainText(val)
        if hasattr(widget, "setValue"):
            try:
                widget.setValue(val)
            except Exception:
                pass

    def _commit_vec(self, p: Param, boxes):
        if p.kind == "vec3":
            val = np.array([b.value() for b in boxes], dtype=float)
        else:
            val = tuple(int(b.value()) for b in boxes)
        self._commit(p, val)

    def _commit(self, p: Param, value):
        try:
            apply_value(p, value)
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "参数写入失败", f"{p.name}: {exc}")
            return
        self.changed.emit()
"""Data inspector: particle properties, tables with plotting, attributes, cell."""
from __future__ import annotations

from typing import Any, Optional

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

try:
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    _MPL = True
except Exception:  # pragma: no cover
    _MPL = False


class PlotCanvas(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        if _MPL:
            self.fig = Figure(figsize=(4, 3), dpi=100, facecolor="#181b21")
            self.canvas = FigureCanvas(self.fig)
            lay.addWidget(self.canvas)
        else:
            self.fig = None
            lay.addWidget(QtWidgets.QLabel("未安装 matplotlib，无法绘图"))

    def plot(self, x, y, xlabel="x", ylabel="y", title=""):
        if not _MPL:
            return
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.set_facecolor("#1b1e24")
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        if y.ndim == 1:
            ax.plot(x, y, color="#5c9cff", lw=1.4)
        else:
            for i in range(y.shape[1]):
                ax.plot(x, y[:, i], lw=1.2, label=f"col {i}")
            ax.legend(facecolor="#20242b", edgecolor="#333945", labelcolor="#c9d1d9", fontsize=7)
        ax.set_xlabel(xlabel, color="#9aa4b2", fontsize=8)
        ax.set_ylabel(ylabel, color="#9aa4b2", fontsize=8)
        ax.set_title(title, color="#d7dae0", fontsize=9)
        ax.tick_params(colors="#8f99a8", labelsize=7)
        for spine in ax.spines.values():
            spine.set_color("#333945")
        ax.grid(True, color="#2a2e37", lw=0.6, alpha=0.8)
        self.fig.tight_layout()
        self.canvas.draw_idle()


class InspectorPanel(QtWidgets.QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        self.summary = QtWidgets.QLabel("—")
        self.summary.setObjectName("panelHint")
        lay.addWidget(self.summary)

        self.tabs = QtWidgets.QTabWidget()
        lay.addWidget(self.tabs, 1)

        # --- properties -------------------------------------------------
        self.prop_table = QtWidgets.QTableWidget(0, 6)
        self.prop_table.setHorizontalHeaderLabels(["Property", "Components", "Min", "Max", "Mean", "Sample"])
        self.prop_table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.prop_table.verticalHeader().setVisible(False)
        self.prop_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tabs.addTab(self.prop_table, "Particles")

        # --- particle types ---------------------------------------------
        self.types_table = QtWidgets.QTableWidget(0, 5)
        self.types_table.setHorizontalHeaderLabels(["Type ID", "Name", "Color", "Radius", "Count"])
        self.types_table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.types_table.verticalHeader().setVisible(False)
        self.types_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tabs.addTab(self.types_table, "Types")

        # --- tables -----------------------------------------------------
        page = QtWidgets.QWidget()
        pl = QtWidgets.QVBoxLayout(page)
        pl.setContentsMargins(6, 6, 6, 6)
        top = QtWidgets.QHBoxLayout()
        self.table_combo = QtWidgets.QComboBox()
        self.table_combo.currentTextChanged.connect(self._show_table)
        top.addWidget(QtWidgets.QLabel("Table"))
        top.addWidget(self.table_combo, 1)
        self.btn_csv = QtWidgets.QPushButton("Export CSV")
        self.btn_csv.clicked.connect(self._export_csv)
        top.addWidget(self.btn_csv)
        pl.addLayout(top)
        split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.table_view = QtWidgets.QTableWidget(0, 4)
        self.table_view.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.table_view.verticalHeader().setVisible(False)
        self.table_view.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.plot = PlotCanvas()
        split.addWidget(self.table_view)
        split.addWidget(self.plot)
        split.setSizes([320, 460])
        pl.addWidget(split, 1)
        self.tabs.addTab(page, "Tables")

        # --- attributes --------------------------------------------------
        self.attr_table = QtWidgets.QTableWidget(0, 2)
        self.attr_table.setHorizontalHeaderLabels(["名称", "值"])
        self.attr_table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.attr_table.verticalHeader().setVisible(False)
        self.attr_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tabs.addTab(self.attr_table, "Global Attributes")

        # --- cell --------------------------------------------------------
        self.cell_view = QtWidgets.QPlainTextEdit()
        self.cell_view.setReadOnly(True)
        self.cell_view.setFont(QtGui.QFont("Consolas", 10))
        self.tabs.addTab(self.cell_view, "Simulation Cell")
        self.tabs.removeTab(self.tabs.indexOf(self.attr_table))
        self.tabs.addTab(self.attr_table, "Global Attributes")

        self.session.selection_changed.connect(self.refresh)
        self.session.data_changed.connect(self.refresh)
        self.session.frame_changed.connect(lambda _: self.refresh())
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self):
        self.summary.setText(self._summary_text())
        try:
            data = self.session.compute()
        except Exception as exc:  # noqa: BLE001
            self.summary.setText(f"管线错误: {str(exc)[:180]}")
            return
        if data is None:
            self.prop_table.setRowCount(0)
            self.attr_table.setRowCount(0)
            self.cell_view.setPlainText("No data loaded")
            self.table_combo.clear()
            return
        self._fill_properties(data)
        self._fill_types(data)
        self._fill_attributes(data)
        self._fill_cell(data)
        self._fill_table_selector(data)

    def _summary_text(self) -> str:
        pipe = self.session.current
        if pipe is None:
            return "No data loaded — File → Open"
        try:
            data = self.session.compute()
            n = data.particles.count if data.particles is not None else 0
            return f"{n:,} particles · frame {self.session.frame + 1}/{self.session.num_frames()} · {len(pipe.modifiers)} modifiers"
        except Exception as exc:  # noqa: BLE001
            return f"Pipeline error: {str(exc)[:200]}"

    def _fill_properties(self, data):
        self.prop_table.setRowCount(0)
        if data.particles is None:
            return
        for name in data.particles.keys():
            try:
                prop = data.particles[name]
                arr = np.asarray(prop[...])
            except Exception:
                continue
            row = self.prop_table.rowCount()
            self.prop_table.insertRow(row)
            arr2 = arr.reshape(arr.shape[0], -1) if arr.ndim > 1 else arr.reshape(-1, 1)
            try:
                mins = np.nanmin(arr2, axis=0)
                maxs = np.nanmax(arr2, axis=0)
                means = np.nanmean(arr2, axis=0)
            except Exception:
                mins, maxs, means = [], [], []
            def rng(v):
                if len(v) == 1:
                    return f"{v[0]:.5g}"
                return "[" + ", ".join(f"{x:.4g}" for x in np.ravel(v)) + "]"
            example = arr2[0] if arr2.size else np.array([])
            vals = [name, str(arr2.shape[1]), rng(mins), rng(maxs), rng(means), rng(example)]
            for c, text in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(text)
                self.prop_table.setItem(row, c, item)

    def _fill_types(self, data):
        self.types_table.setRowCount(0)
        if data.particles is None:
            return
        try:
            pt = data.particles["Particle Type"]
            types = list(pt.types)
        except Exception:
            return
        counts = {}
        try:
            ids = np.asarray(pt[...]).ravel().astype(int)
            uniq, cnt = np.unique(ids, return_counts=True)
            counts = {int(u): int(c) for u, c in zip(uniq, cnt)}
        except Exception:
            pass
        for t in types:
            row = self.types_table.rowCount()
            self.types_table.insertRow(row)
            tid = getattr(t, "id", getattr(t, "identifier", ""))
            self.types_table.setItem(row, 0, QtWidgets.QTableWidgetItem(str(tid)))
            self.types_table.setItem(row, 1, QtWidgets.QTableWidgetItem(getattr(t, "name", "") or ""))
            color = getattr(t, "color", None)
            if color is not None:
                try:
                    r, g, b = [float(c) for c in color[:3]]
                    item = QtWidgets.QTableWidgetItem(f"{r:.2f}, {g:.2f}, {b:.2f}")
                    item.setBackground(QtGui.QBrush(QtGui.QColor(int(r * 255), int(g * 255), int(b * 255))))
                    if r + g + b < 1.5:
                        item.setForeground(QtGui.QBrush(QtGui.QColor("#ffffff")))
                    self.types_table.setItem(row, 2, item)
                except Exception:
                    self.types_table.setItem(row, 2, QtWidgets.QTableWidgetItem(""))
            else:
                self.types_table.setItem(row, 2, QtWidgets.QTableWidgetItem(""))
            radius = float(getattr(t, "radius", 0.0) or 0.0)
            self.types_table.setItem(row, 3, QtWidgets.QTableWidgetItem(f"{radius:.3f}"))
            try:
                n = counts.get(int(tid), 0)
            except Exception:
                n = 0
            self.types_table.setItem(row, 4, QtWidgets.QTableWidgetItem(str(n)))

    def _fill_attributes(self, data):
        self.attr_table.setRowCount(0)
        try:
            items = list(data.attributes.items())
        except Exception:
            return
        for k, v in items:
            row = self.attr_table.rowCount()
            self.attr_table.insertRow(row)
            self.attr_table.setItem(row, 0, QtWidgets.QTableWidgetItem(str(k)))
            self.attr_table.setItem(row, 1, QtWidgets.QTableWidgetItem(str(v)))

    def _fill_cell(self, data):
        cell = getattr(data, "cell", None)
        if cell is None:
            self.cell_view.setPlainText("This data set has no simulation cell (non-periodic).")
            return
        try:
            m = np.asarray(cell)
        except Exception:
            self.cell_view.setPlainText("Cannot read simulation cell.")
            return
        lines = ["Simulation cell matrix (3x4, last column = origin):", np.array2string(m, precision=6, suppress_small=False)]
        try:
            lines.append(f"\nPeriodic boundaries (PBC): {tuple(bool(x) for x in cell.pbc)}")
            lines.append(f"Volume: {float(cell.volume):.6g}")
        except Exception:
            pass
        self.cell_view.setPlainText("\n".join(lines))

    def _fill_table_selector(self, data):
        names = []
        try:
            names = list(data.tables.keys())
        except Exception:
            pass
        current = self.table_combo.currentText()
        if names == [self.table_combo.itemText(i) for i in range(self.table_combo.count())]:
            return
        self.table_combo.blockSignals(True)
        self.table_combo.clear()
        self.table_combo.addItems(names)
        if current in names:
            self.table_combo.setCurrentText(current)
        self.table_combo.blockSignals(False)
        if names:
            self._show_table(self.table_combo.currentText())
        else:
            self.table_view.setRowCount(0)

    def _table_obj(self, name: str):
        try:
            data = self.session.compute()
            return data.tables.get(name) if data else None
        except Exception:
            return None

    def _show_table(self, name: str):
        table = self._table_obj(name)
        if table is None:
            self.table_view.setRowCount(0)
            return
        try:
            xy = np.asarray(table.xy(), dtype=float)
            x = xy[:, 0].ravel()
            y = xy[:, 1:]
        except Exception:
            try:
                x = np.asarray(table.x, dtype=float).ravel()
                y = np.asarray(table.y, dtype=float)
            except Exception:
                return
        if y.ndim == 1:
            y2 = y.reshape(-1, 1)
        else:
            y2 = y
        n = min(len(x), y2.shape[0])
        x = x[:n]
        y2 = y2[:n]
        self.table_view.setColumnCount(1 + y2.shape[1])
        headers = ["x"] + [f"y{i}" if y2.shape[1] > 1 else "y" for i in range(y2.shape[1])]
        self.table_view.setHorizontalHeaderLabels(headers)
        rows = min(len(x), 500)
        self.table_view.setRowCount(rows)
        for i in range(rows):
            self.table_view.setItem(i, 0, QtWidgets.QTableWidgetItem(f"{x[i]:.6g}"))
            for j in range(y2.shape[1]):
                self.table_view.setItem(i, 1 + j, QtWidgets.QTableWidgetItem(f"{y2[i, j]:.6g}"))
        try:
            xlabel = table.axis_label_x or "x"
            ylabel = table.axis_label_y or "y"
        except Exception:
            xlabel, ylabel = "x", "y"
        try:
            self.plot.plot(x, y2[:, 0] if y2.shape[1] == 1 else y2, xlabel, ylabel, name)
        except Exception:
            pass

    def _export_csv(self):
        name = self.table_combo.currentText()
        if not name:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "导出表格", f"{name}.csv", "CSV (*.csv)")
        if not path:
            return
        table = self._table_obj(name)
        if table is None:
            return
        try:
            x = np.asarray(table.x).ravel()
            y = np.asarray(table.y)
            y2 = y.reshape(-1, 1) if y.ndim == 1 else y
            arr = np.column_stack([x, y2])
            np.savetxt(path, arr, delimiter=",", header="x," + ",".join(f"y{i}" for i in range(y2.shape[1])),
                       comments="")
            self.session.status_message.emit(f"已导出 {path}")
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "导出失败", str(exc))
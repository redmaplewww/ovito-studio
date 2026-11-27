"""Render, export and capability dialogs."""
from __future__ import annotations

import os
import time

from PySide6 import QtCore, QtGui, QtWidgets

import ovito
from ovito.vis import AnariRenderer, OSPRayRenderer, StandardRenderer, TachyonRenderer

from .param_editor import ParamEditor
from ..core.guard import busy

RENDERERS = {
    "Standard / OpenGL（快速预览）": StandardRenderer,
    "Tachyon（CPU 光线追踪）": TachyonRenderer,
    "OSPRay（CPU 光线追踪）": OSPRayRenderer,
    "ANARI / VisRTX（NVIDIA GPU）": AnariRenderer,
}


class RenderDialog(QtWidgets.QDialog):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setWindowTitle("渲染")
        self.resize(560, 720)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        form = QtWidgets.QFormLayout()
        self.renderer_combo = QtWidgets.QComboBox()
        self.renderer_combo.addItems(list(RENDERERS.keys()))
        self.renderer_combo.currentTextChanged.connect(self._switch_renderer)
        form.addRow("渲染器", self.renderer_combo)
        self.renderer = TachyonRenderer()
        self.renderer_combo.setCurrentIndex(1)

        self.preset_combo = QtWidgets.QComboBox()
        self.preset_combo.addItems(["1280 × 720", "1920 × 1080", "960 × 540", "800 × 600", "自定义"])
        self.preset_combo.setCurrentIndex(0)
        self.preset_combo.currentTextChanged.connect(self._apply_preset)
        form.addRow("分辨率", self.preset_combo)

        size_row = QtWidgets.QWidget()
        sl = QtWidgets.QHBoxLayout(size_row)
        sl.setContentsMargins(0, 0, 0, 0)
        self.width_spin = QtWidgets.QSpinBox()
        self.width_spin.setRange(64, 8192)
        self.width_spin.setValue(1280)
        self.height_spin = QtWidgets.QSpinBox()
        self.height_spin.setRange(64, 8192)
        self.height_spin.setValue(720)
        sl.addWidget(self.width_spin)
        sl.addWidget(QtWidgets.QLabel("×"))
        sl.addWidget(self.height_spin)
        form.addRow("像素", size_row)

        bg_row = QtWidgets.QWidget()
        bl = QtWidgets.QHBoxLayout(bg_row)
        bl.setContentsMargins(0, 0, 0, 0)
        self.bg_btn = QtWidgets.QPushButton()
        self.bg_btn.setFixedHeight(24)
        self.bg_btn.clicked.connect(self._pick_bg)
        bl.addWidget(self.bg_btn)
        bl.addStretch(1)
        form.addRow("背景", bg_row)
        self._sync_bg()

        self.frame_label = QtWidgets.QLabel()
        form.addRow("当前帧", self.frame_label)
        lay.addLayout(form)

        self.settings_group = QtWidgets.QGroupBox("渲染器参数")
        gl = QtWidgets.QVBoxLayout(self.settings_group)
        self.settings_editor = ParamEditor()
        gl.addWidget(self.settings_editor)
        lay.addWidget(self.settings_group, 1)

        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        lay.addWidget(line)

        img_row = QtWidgets.QHBoxLayout()
        self.path_edit = QtWidgets.QLineEdit(os.path.join(os.path.expanduser("~"), "ovito_render.png"))
        browse = QtWidgets.QPushButton("…")
        browse.clicked.connect(self._browse)
        btn_img = QtWidgets.QPushButton("渲染图像")
        btn_img.setObjectName("primary")
        btn_img.clicked.connect(self._render_image)
        img_row.addWidget(QtWidgets.QLabel("输出"))
        img_row.addWidget(self.path_edit, 1)
        img_row.addWidget(browse)
        img_row.addWidget(btn_img)
        lay.addLayout(img_row)

        anim = QtWidgets.QGroupBox("动画")
        al = QtWidgets.QFormLayout(anim)
        self.start_spin = QtWidgets.QSpinBox()
        self.end_spin = QtWidgets.QSpinBox()
        self.fps_spin = QtWidgets.QSpinBox()
        self.fps_spin.setRange(1, 120)
        self.fps_spin.setValue(30)
        ar = QtWidgets.QHBoxLayout()
        ar.addWidget(self.start_spin)
        ar.addWidget(QtWidgets.QLabel("→"))
        ar.addWidget(self.end_spin)
        al.addRow("帧范围", ar)
        al.addRow("FPS", self.fps_spin)
        self.anim_path = QLineEditWithButton(os.path.join(os.path.expanduser("~"), "ovito_animation.mp4"))
        al.addRow("输出文件", self.anim_path)
        btn_anim = QtWidgets.QPushButton("渲染动画")
        btn_anim.clicked.connect(self._render_anim)
        al.addRow("", btn_anim)
        lay.addWidget(anim)
        self._refresh_frames()
        self._switch_renderer(self.renderer_combo.currentText())

    # ------------------------------------------------------------------
    def _refresh_frames(self):
        n = self.session.num_frames()
        self.start_spin.setRange(0, max(0, n - 1))
        self.end_spin.setRange(0, max(0, n - 1))
        self.end_spin.setValue(max(0, n - 1))
        self.frame_label.setText(f"{self.session.frame + 1} / {n}")

    def _switch_renderer(self, name):
        cls = RENDERERS.get(name)
        if cls is None:
            return
        self.renderer = cls()
        if hasattr(self, "settings_editor"):
            self.settings_editor.set_object(self.renderer, title=name, subtitle="Renderer settings")

    def _apply_preset(self, text):
        if "自定义" in text:
            return
        try:
            w, h = [int(x) for x in text.replace("×", "x").split("x")]
            self.width_spin.setValue(w)
            self.height_spin.setValue(h)
        except Exception:
            pass

    def _sync_bg(self):
        c = ovito.scene.render_settings.background_color
        r, g, b = [int(max(0, min(1, float(x))) * 255) for x in c[:3]]
        self.bg_btn.setStyleSheet(f"background:rgb({r},{g},{b});border:1px solid #3a414d;border-radius:4px;")

    def _pick_bg(self):
        c = ovito.scene.render_settings.background_color
        qc = QtGui.QColor(int(c[0] * 255), int(c[1] * 255), int(c[2] * 255))
        chosen = QtGui.QColorDialog.getColor(qc, self, "背景颜色")
        if chosen.isValid():
            ovito.scene.render_settings.background_color = (chosen.redF(), chosen.greenF(), chosen.blueF())
            self._sync_bg()

    def _browse(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "保存渲染图", self.path_edit.text(),
                                                       "PNG (*.png);;JPEG (*.jpg);;TIFF (*.tif)")
        if path:
            self.path_edit.setText(path)

    def _render_image(self):
        Q = QtWidgets.QApplication
        Q.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            t0 = time.perf_counter()
            bg = tuple(float(x) for x in ovito.scene.render_settings.background_color[:3])
            with busy():
                img = self.session.viewport.render_image(
                    size=(self.width_spin.value(), self.height_spin.value()),
                    renderer=self.renderer, background=bg)
            path = self.path_edit.text().strip()
            if not img.save(path):
                raise RuntimeError(f"无法写入 {path}")
            ms = (time.perf_counter() - t0) * 1000
            self.session.status_message.emit(f"渲染完成: {path}  ({ms:.0f} ms)")
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "渲染失败", str(exc))
        finally:
            Q.restoreOverrideCursor()

    def _render_anim(self):
        start, end = self.start_spin.value(), self.end_spin.value()
        if end < start:
            QtWidgets.QMessageBox.information(self, "帧范围", "结束帧必须大于等于起始帧")
            return
        path = self.anim_path.text().strip()
        if not path:
            return
        prog = QtWidgets.QProgressDialog("正在渲染动画…", None, 0, 0, self)
        prog.setWindowModality(QtCore.Qt.WindowModal)
        prog.show()
        QtWidgets.QApplication.processEvents()
        try:
            bg = tuple(float(x) for x in ovito.scene.render_settings.background_color[:3])
            with busy():
                self.session.viewport.render_anim(
                    filename=path,
                    size=(self.width_spin.value(), self.height_spin.value()),
                    fps=self.fps_spin.value(),
                    renderer=self.renderer,
                    range=(start, end),
                    background=bg,
                )
            self.session.status_message.emit(f"动画完成: {path}")
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "动画渲染失败", str(exc))
        finally:
            prog.close()


class QLineEditWithButton(QtWidgets.QWidget):
    def __init__(self, text="", parent=None):
        super().__init__(parent)
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.edit = QtWidgets.QLineEdit(text)
        btn = QtWidgets.QPushButton("…")
        btn.setFixedWidth(30)
        btn.clicked.connect(self._browse)
        lay.addWidget(self.edit, 1)
        lay.addWidget(btn)

    def text(self):
        return self.edit.text()

    def _browse(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "选择输出文件", self.edit.text(),
                                                       "MP4 (*.mp4);;GIF (*.gif);;PNG 序列 (*.png)")
        if path:
            self.edit.setText(path)


class ExportDialog(QtWidgets.QDialog):
    FORMATS = [
        ("LAMMPS 轨迹", "lammps/dump", ".dump"),
        ("LAMMPS 数据文件", "lammps/data", ".data"),
        ("XYZ", "xyz", ".xyz"),
        ("Extended XYZ", "extxyz", ".xyz"),
        ("VASP POSCAR", "vasp/poscar", "POSCAR"),
        ("PDB", "pdb", ".pdb"),
        ("GSD", "gsd", ".gsd"),
        ("IMD", "imd", ".imd"),
        ("VTK 三角网格", "vtk/trimesh", ".vtk"),
        ("STL", "stl", ".stl"),
        ("OBJ", "obj", ".obj"),
        ("glTF", "gltf", ".gltf"),
        ("NumPy 数组", "numpy", ".npy"),
    ]

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setWindowTitle("导出数据")
        self.resize(520, 170)
        lay = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.combo = QtWidgets.QComboBox()
        self.combo.addItems([f[0] for f in self.FORMATS])
        form.addRow("格式", self.combo)
        row = QtWidgets.QWidget()
        rl = QtWidgets.QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        self.path = QtWidgets.QLineEdit(os.path.join(os.path.expanduser("~"), "export.dump"))
        btn = QtWidgets.QPushButton("…")
        btn.clicked.connect(self._browse)
        rl.addWidget(self.path, 1)
        rl.addWidget(btn)
        form.addRow("文件", row)
        lay.addLayout(form)
        lay.addStretch(1)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Cancel)
        ok = buttons.addButton("导出", QtWidgets.QDialogButtonBox.AcceptRole)
        ok.setObjectName("primary")
        buttons.rejected.connect(self.reject)
        ok.clicked.connect(self._export)
        lay.addWidget(buttons)

    def _browse(self):
        ext = self.FORMATS[self.combo.currentIndex()][2]
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "导出", self.path.text(), f"*{ext}")
        if path:
            self.path.setText(path)

    def _export(self):
        fmt = self.FORMATS[self.combo.currentIndex()][1]
        try:
            self.session.export(self.path.text(), fmt)
            self.session.status_message.emit(f"已导出 {self.path.text()}")
            self.accept()
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "导出失败", str(exc))


class FeatureMatrixDialog(QtWidgets.QDialog):
    ROWS = [
        ("Python 脚本修改器", "已内置", "PythonScriptModifier 可直接执行脚本"),
        ("Bader 电荷积分", "已内置", "BaderChargeIntegrationModifier"),
        ("环查找 / 键序 / 键分析", "已内置", "FindRings（需键拓扑）、BondOrder、BondAnalysis"),
        ("空间分箱 / 时间平均 / 时间序列", "已内置", "SpatialBinning、TimeAveraging、TimeSeries"),
        ("Voronoi / Wigner-Seitz / DXA", "已内置", "VoronoiAnalysis、WignerSeitz、DislocationAnalysis"),
        ("Tachyon 光线追踪", "已内置", "CPU 渲染，无需许可"),
        ("OSPRay 光线追踪", "已内置", "CPU/GPU 渲染"),
        ("ANARI / NVIDIA VisRTX", "需硬件", "需要 CUDA 显卡与 NVIDIA 驱动"),
        ("多管线场景", "已实现", "可同时加载多条管线并在树中管理"),
        ("ASE 数据库 / 轨迹导入", "API 可用", "ovito.io.ase 模块"),
        ("glTF 3D 场景导出", "已实现", "导出对话框中的 glTF 格式"),
        ("Python 扩展（自定义修改器/读写器）", "API 可用", "继承基类后在脚本中注册；UI 暂不支持可视化注册"),
        ("远程 SSH 数据访问", "未接线", "wheel 内含 ssh 插件，但本 UI 尚未提供连接面板"),
        ("在 OVITO 内运行 LAMMPS", "不提供", "Python 模块没有内嵌 LAMMPS 执行器"),
        ("AI Agent 集成", "不提供", "可用外部 coding agent 通过控制台驱动"),
        ("Python 代码生成", "等价可用", "控制台可直接生成/执行等价脚本"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("功能覆盖：OVITO Pro vs 本应用")
        self.resize(920, 620)
        lay = QtWidgets.QVBoxLayout(self)
        head = QtWidgets.QLabel(
            "本应用直接驱动 MIT 许可的 ovito Python 模块。Pro 桌面版付费的核心是应用外壳；"
            "其分析引擎与渲染器在本模块中均可调用。下表为本 UI 的实现情况。"
        )
        head.setWordWrap(True)
        head.setObjectName("panelHint")
        lay.addWidget(head)
        table = QtWidgets.QTableWidget(len(self.ROWS), 3)
        table.setHorizontalHeaderLabels(["Pro 功能", "状态", "说明"])
        table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        for i, (name, status, note) in enumerate(self.ROWS):
            table.setItem(i, 0, QtWidgets.QTableWidgetItem(name))
            si = QtWidgets.QTableWidgetItem(status)
            si.setForeground(QtGui.QBrush(QtGui.QColor("#5cd65c" if status in ("已内置", "已实现", "API 可用", "等价可用") else "#f2c94c")))
            table.setItem(i, 1, si)
            table.setItem(i, 2, QtWidgets.QTableWidgetItem(note))
        lay.addWidget(table, 1)
        btn = QtWidgets.QPushButton("关闭")
        btn.clicked.connect(self.accept)
        lay.addWidget(btn, 0, QtCore.Qt.AlignRight)
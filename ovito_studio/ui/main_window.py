"""Main window — OVITO Basic layout: 2x2 viewports + right command panel."""
from __future__ import annotations

import os

from PySide6 import QtCore, QtGui, QtWidgets

import ovito

from ..core.session import Session
from .agent_dialog import AgentPanel
from .command_panel import CommandPanel
from .console_panel import ConsolePanel
from .dialogs import ExportDialog, FeatureMatrixDialog, RenderDialog
from .inspector_panel import InspectorPanel
from .theme import apply_theme, qss
from .viewport_grid import ViewportGrid

OPEN_FILTERS = (
    "All supported formats (*.*);;"
    "LAMMPS (*.dump *.lammpstrj *.data *.lmp);;"
    "XYZ / Extended XYZ (*.xyz *.extxyz);;"
    "VASP (*.vasp POSCAR OUTCAR *.poscar);;"
    "GSD / HOOMD (*.gsd);;"
    "PDB (*.pdb);;"
    "CFG (*.cfg);;"
    "CIF (*.cif);;"
    "XSF (*.xsf);;"
    "Other (*.*)"
)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OVITO Studio (Open Visualization Tool)")
        self.resize(1780, 920)
        self._theme = "light"
        self.setStyleSheet(qss("light"))
        self.setAcceptDrops(True)
        self.session = Session()
        self.session.scene.render_settings.background_color = (0.0, 0.0, 0.0)

        self._play_timer = QtCore.QTimer(self)
        self._play_timer.setInterval(250)
        self._play_timer.timeout.connect(self._advance_frame)
        self._playing = False

        self._build_central()
        self._build_docks()
        self._build_actions()
        self._wire()
        self._update_frame_range()
        self._update_status()
        self.grid.request_render(120)

    # ==================================================================
    def _build_central(self):
        central = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(4, 4, 4, 2)
        lay.setSpacing(3)

        self.grid = ViewportGrid(self.session)
        lay.addWidget(self.grid, 1)

        frame_bar = QtWidgets.QWidget()
        fl = QtWidgets.QHBoxLayout(frame_bar)
        fl.setContentsMargins(2, 0, 2, 0)
        fl.setSpacing(2)
        self.frame_label = QtWidgets.QLabel("0 / 0")
        self.frame_label.setMinimumWidth(56)
        fl.addWidget(self.frame_label)
        fl.addSpacing(12)
        self.btn_first = self._nav_button(QtWidgets.QStyle.SP_MediaSkipBackward, "First frame", lambda: self.session.set_frame(0))
        self.btn_prev = self._nav_button(QtWidgets.QStyle.SP_MediaSeekBackward, "Previous frame", lambda: self.session.set_frame(self.session.frame - 1))
        self.btn_play = self._nav_button(QtWidgets.QStyle.SP_MediaPlay, "Play / pause", self._toggle_play)
        self.btn_next = self._nav_button(QtWidgets.QStyle.SP_MediaSeekForward, "Next frame", lambda: self.session.set_frame(self.session.frame + 1))
        self.btn_last = self._nav_button(QtWidgets.QStyle.SP_MediaSkipForward, "Last frame", lambda: self.session.set_frame(self.session.num_frames() - 1))
        for b in (self.btn_first, self.btn_prev, self.btn_play, self.btn_next, self.btn_last):
            fl.addWidget(b)
        fl.addSpacing(8)
        self.frame_spin = QtWidgets.QSpinBox()
        self.frame_spin.setRange(0, 0)
        self.frame_spin.setFixedWidth(70)
        self.frame_spin.valueChanged.connect(self._on_slider)
        fl.addWidget(QtWidgets.QLabel("Frame"))
        fl.addWidget(self.frame_spin)
        self.frame_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.frame_slider.setRange(0, 0)
        self.frame_slider.valueChanged.connect(self._on_slider)
        fl.addWidget(self.frame_slider, 1)
        fit_btn = QtWidgets.QToolButton()
        fit_btn.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_BrowserReload))
        fit_btn.setToolTip("Zoom all (Ctrl+F)")
        fit_btn.clicked.connect(lambda: self.grid.fit())
        fl.addWidget(fit_btn)
        lay.addWidget(frame_bar)

        self.setCentralWidget(central)

    def _nav_button(self, icon_name, tip, slot):
        b = QtWidgets.QToolButton()
        b.setIcon(self.style().standardIcon(icon_name))
        b.setToolTip(tip)
        b.setAutoRaise(True)
        b.setFixedSize(24, 22)
        b.clicked.connect(slot)
        return b

    def _build_docks(self):
        self.command_panel = CommandPanel(self.session)
        right = QtWidgets.QDockWidget("Command Panel", self)
        right.setObjectName("dock_command")
        right.setWidget(self.command_panel)
        right.setMinimumWidth(400)
        right.setTitleBarWidget(QtWidgets.QWidget())
        self.addDockWidget(QtCore.Qt.RightDockWidgetArea, right)
        self.right_dock = right

        self.agent_panel = AgentPanel(self.session, self.grid, theme=self._theme, parent=self)
        agent = QtWidgets.QDockWidget("AI Assistant", self)
        agent.setObjectName("dock_agent")
        agent.setWidget(self.agent_panel)
        agent.setMinimumWidth(340)
        agent.setTitleBarWidget(QtWidgets.QWidget())
        agent.setFeatures(QtWidgets.QDockWidget.NoDockWidgetFeatures)
        self.addDockWidget(QtCore.Qt.RightDockWidgetArea, agent)
        self.splitDockWidget(right, agent, QtCore.Qt.Horizontal)
        self.agent_dock = agent
        self.agent_panel.close_requested.connect(agent.hide)
        agent.visibilityChanged.connect(self._on_agent_visibility)
        self.setCorner(QtCore.Qt.BottomRightCorner, QtCore.Qt.RightDockWidgetArea)

        self.inspector = InspectorPanel(self.session)
        self.console = ConsolePanel(self.session)
        bottom_tabs = QtWidgets.QTabWidget()
        bottom_tabs.addTab(self.inspector, "Data Inspector")
        bottom_tabs.addTab(self.console, "Python Console")
        bottom = QtWidgets.QDockWidget("Data", self)
        bottom.setObjectName("dock_data")
        bottom.setWidget(bottom_tabs)
        bottom.setMinimumHeight(150)
        bottom.setTitleBarWidget(QtWidgets.QWidget())
        self.addDockWidget(QtCore.Qt.BottomDockWidgetArea, bottom)
        self.bottom_dock = bottom
        self.resizeDocks([right, agent], [430, 380], QtCore.Qt.Horizontal)
        self.resizeDocks([bottom], [190], QtCore.Qt.Vertical)

    # ==================================================================
    def _build_actions(self):
        mb = self.menuBar()

        def act(text, slot, shortcut=None, tip=None, icon=None):
            a = QtGui.QAction(text, self)
            if shortcut:
                a.setShortcut(QtGui.QKeySequence(shortcut))
            if tip:
                a.setToolTip(tip)
            if icon is not None:
                a.setIcon(self.style().standardIcon(icon))
            a.triggered.connect(slot)
            return a

        F = QtWidgets.QStyle
        m_file = mb.addMenu("File")
        self.act_open = act("Open Files…", self.open_file, "Ctrl+O", icon=F.SP_DialogOpenButton)
        self.act_save = act("Save Session…", self.save_session, "Ctrl+S", icon=F.SP_DialogSaveButton)
        m_file.addActions([self.act_open,
                           act("Open Session…", self.open_session, "Ctrl+Shift+O"),
                           self.act_save,
                           act("Export Data…", self.export_data, "Ctrl+E"),
                           act("New Scene", self.new_scene)])
        m_file.addSeparator()
        m_file.addAction(act("Exit", self.close, "Ctrl+Q"))

        m_edit = mb.addMenu("Edit")
        m_edit.addAction(act("Delete Modifier", self.delete_modifier, "Del"))
        m_edit.addAction(act("Duplicate Modifier", self.session.duplicate_modifier, "Ctrl+D"))
        m_edit.addAction(act("Move Up", lambda: self.session.move_modifier(-1), "Ctrl+Up"))
        m_edit.addAction(act("Move Down", lambda: self.session.move_modifier(1), "Ctrl+Down"))

        m_view = mb.addMenu("View")
        m_view.addAction(act("Zoom All", lambda: self.grid.fit(), "Ctrl+F"))
        m_view.addSeparator()
        m_view.addAction(act("Top", lambda: self.grid.set_view("Top"), "Ctrl+1"))
        m_view.addAction(act("Front", lambda: self.grid.set_view("Front"), "Ctrl+2"))
        m_view.addAction(act("Left", lambda: self.grid.set_view("Left"), "Ctrl+3"))
        m_view.addAction(act("Perspective", lambda: self.grid.set_view("Perspective")))
        m_view.addAction(act("Orthographic", lambda: self.grid.set_view("Ortho")))
        m_view.addSeparator()
        m_view.addAction(act("Background Color…", self.pick_background))
        theme = m_view.addMenu("Theme")
        theme.addAction(act("OVITO Light", lambda: self.set_theme("light")))
        theme.addAction(act("Dark", lambda: self.set_theme("dark")))

        m_render = mb.addMenu("Render")
        m_render.addAction(act("Render Image / Animation…", self.open_render, "Ctrl+R"))

        m_agent = mb.addMenu("Agent")
        self.act_agent = act("AI Assistant", self._toggle_agent, "Ctrl+Shift+A",
                             tip="内置 Pi Agent：读取场景并在确认后执行受限操作",
                             icon=QtWidgets.QStyle.SP_MessageBoxInformation)
        self.act_agent.setCheckable(True)
        m_agent.addAction(self.act_agent)

        m_help = mb.addMenu("Help")
        m_help.addAction(act("Pro Feature Coverage", lambda: FeatureMatrixDialog(self).exec()))
        m_help.addAction(act("About", self.about))

        # --- toolbar -------------------------------------------------
        tb = QtWidgets.QToolBar("Main")
        tb.setObjectName("main_toolbar")
        tb.setMovable(False)
        tb.setIconSize(QtCore.QSize(18, 18))
        tb.addAction(self.act_open)
        tb.addAction(self.act_save)
        tb.addSeparator()
        tb.addAction(act("", lambda: None, icon=F.SP_ArrowBack))   # undo placeholder
        tb.addAction(act("", lambda: None, icon=F.SP_ArrowForward))  # redo placeholder
        tb.addSeparator()
        tb.addAction(act("", self.open_render, icon=F.SP_DesktopIcon, tip="Render"))
        tb.addAction(self.act_agent)
        agent_button = tb.widgetForAction(self.act_agent)
        if agent_button is not None:
            agent_button.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        tb.addSeparator()

        self.quick = QtWidgets.QLineEdit()
        self.quick.setPlaceholderText("Quick command search (Ctrl+P)")
        self.quick.setFixedWidth(240)
        self.quick.returnPressed.connect(self._quick_search)
        tb.addWidget(self.quick)

        tb.addSeparator()
        self.pipe_label = QtWidgets.QLabel("  Display: ")
        self.pipe_label.setToolTip("选择要显示、编辑和检查的数据管线")
        tb.addWidget(self.pipe_label)
        self.pipe_combo = QtWidgets.QComboBox()
        self.pipe_combo.setMinimumWidth(260)
        self.pipe_combo.setToolTip("切换当前展示的数据文件；其他文件仍保留为管线")
        self.pipe_combo.currentIndexChanged.connect(self._on_pipe_combo)
        tb.addWidget(self.pipe_combo)
        self.addToolBar(tb)

        self.act_agent.setChecked(not self.agent_dock.isHidden())

        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, activated=self._focus_quick)

        self.statusBar().clearMessage()
        self.status_left = QtWidgets.QLabel("")
        self.statusBar().addWidget(self.status_left)
        self.status_info = QtWidgets.QLabel("")
        self.statusBar().addPermanentWidget(self.status_info)

    def _wire(self):
        self.session.pipelines_changed.connect(self._on_pipelines_changed)
        self.session.selection_changed.connect(self._on_selection_changed)
        self.session.data_changed.connect(self._on_data_changed)
        self.session.frame_changed.connect(self._on_frame_changed)
        self.session.status_message.connect(lambda s: self.statusBar().showMessage(s, 8000))
        self.grid.activated.connect(lambda _c: self._update_status())
        self.grid.rendered.connect(self._update_status)
        self.grid.files_dropped.connect(self.load_paths)
        self.console.executed.connect(self._on_console)

    # ==================================================================
    def _focus_quick(self):
        self.quick.setFocus()
        self.quick.selectAll()

    def _quick_search(self):
        text = self.quick.text().strip()
        if not text:
            return
        matches = self.command_panel.matching_modifiers(text)
        if not matches:
            self.statusBar().showMessage(f"No modification matches '{text}'", 4000)
            return
        menu = QtWidgets.QMenu(self)
        for title, cls in matches[:40]:
            action = menu.addAction(title)
            action.setData(cls)
        chosen = menu.exec(self.quick.mapToGlobal(QtCore.QPoint(0, self.quick.height())))
        if chosen is not None:
            self.session.append_modifier(chosen.data())
        self.quick.clear()

    def open_file(self):
        paths, _ = QtWidgets.QFileDialog.getOpenFileNames(self, "Open Files", "", OPEN_FILTERS)
        if not paths:
            return
        self.load_paths(paths)

    def load_path(self, path: str):
        try:
            self.session.add_file(path)
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "Cannot open file", str(exc))
            return
        self._update_frame_range()
        self._rebuild_pipe_combo()
        self.statusBar().showMessage(f"Loaded: {path}", 4000)

    def load_paths(self, paths):
        for path in paths:
            self.load_path(path)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            event.acceptProposedAction()
            self.load_paths(paths)

    def new_scene(self):
        self.session.new_scene()
        self._update_frame_range()

    def open_session(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Open Session", "", "OVITO session (*.ovito);;All files (*.*)")
        if not path:
            return
        try:
            self.session.load_session(path)
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "Cannot load session", str(exc))
            return
        self.grid.fit_all()
        self._update_frame_range()

    def save_session(self):
        if not self.session.pipelines:
            QtWidgets.QMessageBox.information(self, "Save Session", "There is no pipeline to save.")
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save Session", "session.ovito", "OVITO session (*.ovito)")
        if not path:
            return
        try:
            self.session.save_session(path)
            self.statusBar().showMessage(f"Session saved: {path}", 6000)
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "Save failed", str(exc))

    def export_data(self):
        if self.session.current is None:
            return
        ExportDialog(self.session, self).exec()

    def open_render(self):
        if self.session.current is None:
            QtWidgets.QMessageBox.information(self, "Render", "Open a data set first.")
            return
        RenderDialog(self.session, self).exec()

    def _toggle_agent(self, checked: bool = False):
        self.agent_dock.setVisible(bool(checked))
        if checked:
            self.agent_dock.raise_()
            self.agent_panel.composer.input.setFocus()

    def _on_agent_visibility(self, visible: bool):
        self.act_agent.blockSignals(True)
        self.act_agent.setChecked(bool(visible))
        self.act_agent.blockSignals(False)

    def open_agent(self):
        self.act_agent.setChecked(True)
        self.agent_dock.show()
        self.agent_dock.raise_()
        self.agent_panel.composer.input.setFocus()

    def closeEvent(self, event):
        self.agent_panel.shutdown()
        super().closeEvent(event)

    def delete_modifier(self):
        self.session.remove_modifier()

    def pick_background(self):
        c = ovito.scene.render_settings.background_color
        qc = QtGui.QColor(int(c[0] * 255), int(c[1] * 255), int(c[2] * 255))
        chosen = QtGui.QColorDialog.getColor(qc, self, "Viewport background")
        if chosen.isValid():
            ovito.scene.render_settings.background_color = (chosen.redF(), chosen.greenF(), chosen.blueF())
            self.grid.request_render(30)

    def set_theme(self, theme: str):
        self._theme = theme
        apply_theme(QtWidgets.QApplication.instance(), theme)
        self.setStyleSheet(qss(theme))
        self.agent_panel.apply_theme(theme)

    # ==================================================================
    def _on_pipelines_changed(self):
        self._rebuild_pipe_combo()
        self._update_frame_range()
        self._update_status()

    def _on_selection_changed(self):
        self._rebuild_pipe_combo()
        self._update_frame_range()
        self._update_status()

    def _on_data_changed(self):
        self.grid.request_render(60)
        self._update_frame_range()
        self._update_status()

    def _on_frame_changed(self, frame: int):
        self._sync_frame_widgets()
        self.grid.request_render(30)
        self._update_status()

    def _on_console(self):
        self.command_panel.rebuild()
        self._update_frame_range()

    def _rebuild_pipe_combo(self):
        self.pipe_combo.blockSignals(True)
        current = self.session.current
        self.pipe_combo.clear()
        for i, pipe in enumerate(self.session.pipelines):
            name = self.session.pipeline_label(pipe)
            self.pipe_combo.addItem(name, pipe)
        if current is not None:
            for i in range(self.pipe_combo.count()):
                if self.pipe_combo.itemData(i) is current:
                    self.pipe_combo.setCurrentIndex(i)
                    break
        self.pipe_combo.blockSignals(False)

    def _on_pipe_combo(self, index):
        if 0 <= index < self.pipe_combo.count():
            pipe = self.pipe_combo.itemData(index)
            if pipe is not None and pipe is not self.session.current:
                self.session.set_current(pipe, None)

    # ==================================================================
    def _update_frame_range(self):
        n = self.session.num_frames()
        if self.session.frame > n - 1:
            self.session.set_frame(n - 1)
        for w in (self.frame_slider, self.frame_spin):
            w.blockSignals(True)
            w.setRange(0, max(0, n - 1))
            w.setValue(self.session.frame)
            w.blockSignals(False)
        self.frame_label.setText(f"{self.session.frame} / {max(0, n - 1)}")

    def _sync_frame_widgets(self):
        for w in (self.frame_slider, self.frame_spin):
            w.blockSignals(True)
            w.setValue(self.session.frame)
            w.blockSignals(False)
        self.frame_label.setText(f"{self.session.frame} / {max(0, self.session.num_frames() - 1)}")

    def _on_slider(self, value):
        if value != self.session.frame:
            self.session.set_frame(value)

    def _toggle_play(self):
        self._playing = not self._playing
        if self._playing:
            self.btn_play.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_MediaPause))
            self._play_timer.start()
        else:
            self.btn_play.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_MediaPlay))
            self._play_timer.stop()

    def _advance_frame(self):
        n = self.session.num_frames()
        self.session.set_frame((self.session.frame + 1) % n)

    def _update_status(self, render_ms: float = None):
        pipe = self.session.current
        if pipe is None:
            self.status_left.setText("")
            self.status_info.setText("")
            return
        try:
            data = self.session.compute()
            count = data.particles.count if data is not None and data.particles is not None else 0
            timestep = self.session.frame
            try:
                timestep = data.attributes.get("Timestep", timestep)
            except Exception:
                pass
            self.status_left.setText(f"{count:,} particles at timestep {timestep}")
        except Exception as exc:  # noqa: BLE001
            self.status_left.setText(f"Pipeline error: {str(exc)[:120]}")
        ms = self.grid.current_ms if render_ms is None else render_ms
        nmod = len(pipe.modifiers)
        self.status_info.setText(f"{ms:.0f} ms   |   {nmod} modifier" + ("" if nmod == 1 else "s"))

    def about(self):
        QtWidgets.QMessageBox.about(
            self, "About OVITO Studio",
            "<b>OVITO Studio</b> — an unofficial desktop shell styled after OVITO Basic.<br><br>"
            f"Driven by the MIT-licensed OVITO Python module {ovito.version_string}.<br>"
            "Analysis, rendering and file I/O are performed by that module; this application "
            "adds the window layout, generic parameter editor, pipeline tree and data inspector.<br><br>"
            "It contains no OVITO Pro code and does not bypass any license mechanism."
        )
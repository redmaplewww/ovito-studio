"""2x2 viewport grid matching OVITO Basic's default layout."""
from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from ovito.vis import Viewport

from ..core.guard import busy
from .viewport_canvas import ViewportCanvas

# (display name, OVITO viewport type) — same order as the OVITO default layout.
LAYOUT = [
    ("Top", Viewport.Type.Top),
    ("Front", Viewport.Type.Front),
    ("Left", Viewport.Type.Left),
    ("Perspective", Viewport.Type.Perspective),
]


class ViewportGrid(QtWidgets.QWidget):
    activated = QtCore.Signal(object)
    rendered = QtCore.Signal(float)
    files_dropped = QtCore.Signal(list)

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.setObjectName("viewportGrid")
        self.session = session
        lay = QtWidgets.QGridLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.canvases = []
        for i, (name, vtype) in enumerate(LAYOUT):
            vp = Viewport(type=vtype)
            canvas = ViewportCanvas(session, viewport=vp, title=name)
            canvas.activated.connect(self._activate)
            canvas.rendered.connect(self._on_rendered)
            canvas.interaction_finished.connect(self._on_interaction_finished)
            canvas.files_dropped.connect(self.files_dropped)
            self.canvases.append(canvas)
            lay.addWidget(canvas, i // 2, i % 2)
        self.active = self.canvases[3]
        self.active.active = True
        # The document/render viewport is the perspective one.
        self.session.viewport = self.active.vp
        self._last_ms = 0.0
        self._display_pipeline = None
        self._visible_pipelines = ()
        self._known_pipelines = {}
        self.session.selection_changed.connect(self._sync_display_selection)
        self.session.pipelines_changed.connect(self._sync_pipeline_list)
        self._sync_pipeline_list()

    # ------------------------------------------------------------------
    def _sync_display_selection(self):
        current = self.session.current
        previous = self._display_pipeline
        if current is previous:
            return

        self._display_pipeline = current
        with busy():
            if previous is not None and id(previous) in self._known_pipelines:
                for canvas in self.canvases:
                    previous.set_viewport_visibility(canvas.vp, False)
            if current is not None and id(current) in self._known_pipelines:
                for canvas in self.canvases:
                    current.set_viewport_visibility(canvas.vp, True)

            if current is not None:
                self.fit_all()
            else:
                self.request_render(30)

    def _sync_pipeline_list(self):
        pipes = self.session.pipelines
        current = self.session.current
        signature = tuple(id(pipe) for pipe in pipes)
        display_changed = current is not self._display_pipeline
        if not display_changed and signature == self._visible_pipelines:
            return

        previous = self._display_pipeline
        known = self._known_pipelines
        added = [pipe for pipe in pipes if known.get(id(pipe)) is not pipe]
        updates = {id(pipe): (pipe, False) for pipe in added}
        if display_changed:
            if previous is not None and any(pipe is previous for pipe in pipes):
                updates[id(previous)] = (previous, False)
            if current is not None:
                updates[id(current)] = (current, True)

        self._display_pipeline = current
        self._visible_pipelines = signature
        self._known_pipelines = {id(pipe): pipe for pipe in pipes}
        with busy():
            for pipe, visible in updates.values():
                for canvas in self.canvases:
                    pipe.set_viewport_visibility(canvas.vp, visible)

            if display_changed and current is not None:
                self.fit_all()
            else:
                self.request_render(30)

    def _activate(self, canvas):
        if self.active is canvas:
            return
        self.active.active = False
        self.active.update()
        self.active = canvas
        canvas.active = True
        canvas.setFocus()
        canvas.update()
        self.activated.emit(canvas)

    def _on_rendered(self, ms):
        self._last_ms = ms
        self.rendered.emit(ms)

    def _on_interaction_finished(self, canvas):
        for other in self.canvases:
            if other is not canvas:
                other.flush_deferred_render()

    def request_render(self, delay: int = 70):
        for c in self.canvases:
            c.request_render(delay)

    def fit(self):
        self.active.fit()
        for c in self.canvases:
            if c is not self.active:
                try:
                    c.vp.zoom_all()
                except Exception:
                    pass
                c.request_render()

    def fit_all(self):
        for c in self.canvases:
            if c.title == "Perspective":
                try:
                    c.set_isometric()
                except Exception:
                    pass
                continue
            try:
                c.vp.zoom_all()
                c.vp.orbit_center = c._center()
            except Exception:
                pass
            c.request_render()

    def set_view(self, kind: str):
        self.active.set_view(kind)
        self.active.request_render()

    @property
    def current_ms(self) -> float:
        return self._last_ms
"""Offscreen-rendered interactive viewport.

OVITO's native interactive OpenGL widget is not usable in this environment, so the
canvas renders through ``Viewport.render_image()`` (which uses the same engine) and
implements orbit / pan / zoom on top of the camera vectors.  This keeps every view
feature functional and lets the app run on machines without a GPU.
"""
from __future__ import annotations

import time
from typing import Optional

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

import ovito
from ovito.vis import OpenGLRenderer, Viewport

from ..core.guard import busy, is_busy


_RENDERING = False
_INTERACTION_OWNER = None

# Internal viewport titles stay in English (used by layout logic); these are the
# Chinese labels drawn in the corner of each viewport.
VIEW_TITLE_ZH = {
    "Top": "顶视图",
    "Bottom": "底视图",
    "Front": "前视图",
    "Back": "后视图",
    "Left": "左视图",
    "Right": "右视图",
    "Perspective": "透视",
}


def _unit(v):
    v = np.asarray(v, dtype=float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else np.array([0.0, 0.0, 1.0])


def _rot(axis, angle):
    axis = _unit(axis)
    c, s = np.cos(angle), np.sin(angle)
    x, y, z = axis
    return np.array([
        [c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
        [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
        [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)],
    ])


class ViewportCanvas(QtWidgets.QWidget):
    rendered = QtCore.Signal(float)  # milliseconds
    activated = QtCore.Signal(object)
    interaction_finished = QtCore.Signal(object)
    files_dropped = QtCore.Signal(list)

    def __init__(self, session, viewport=None, title: str = "", parent=None):
        super().__init__(parent)
        self.session = session
        self.vp: Viewport = viewport if viewport is not None else session.viewport
        self.title = title
        self.active = False
        self.renderer = OpenGLRenderer()
        self._image: Optional[QtGui.QImage] = None
        self._dirty = True
        self._error = ""
        self._last_ms = 0.0
        self._dragging = None
        self._last_pos = None
        self._render_revision = 0
        self._interaction_active = False
        self._final_render_pending = False
        self._preview_scale = 0.5
        self._deferred_render_delay = None
        self._timer = QtCore.QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(70)
        self._timer.timeout.connect(self.render_now)
        self._interaction_timer = QtCore.QTimer(self)
        self._interaction_timer.setSingleShot(True)
        self._interaction_timer.setInterval(16)
        self._interaction_timer.timeout.connect(self._render_interaction)
        self._wheel_idle_timer = QtCore.QTimer(self)
        self._wheel_idle_timer.setSingleShot(True)
        self._wheel_idle_timer.setInterval(120)
        self._wheel_idle_timer.timeout.connect(self._end_interaction)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setMinimumSize(320, 240)

    # ------------------------------------------------------------------ rendering
    def request_render(self, delay: int = 70) -> None:
        self._dirty = True
        self._render_revision += 1
        if _INTERACTION_OWNER is not None:
            if _INTERACTION_OWNER is not self:
                self._deferred_render_delay = delay
                self._timer.stop()
                return
            if self._interaction_active:
                self._timer.stop()
                if not self._interaction_timer.isActive():
                    self._interaction_timer.start()
            else:
                self._interaction_timer.stop()
                self._timer.start(delay)
            return
        self._timer.start(delay)

    def _begin_interaction(self) -> None:
        global _INTERACTION_OWNER
        if _INTERACTION_OWNER is not None and _INTERACTION_OWNER is not self:
            _INTERACTION_OWNER._end_interaction()
        _INTERACTION_OWNER = self
        self._interaction_active = True
        if self._last_ms > 40.0:
            self._preview_scale = min(0.5, max(0.2, 0.5 * (40.0 / self._last_ms) ** 0.5))
        self._timer.stop()
        self._wheel_idle_timer.stop()
        if not self._interaction_timer.isActive():
            self._interaction_timer.start()

    def _end_interaction(self) -> None:
        if not self._interaction_active:
            return
        self._interaction_active = False
        self._interaction_timer.stop()
        self._final_render_pending = True
        # Always replace the low-resolution preview with a full-quality image.
        self.request_render(0)

    def _finish_final_render(self) -> None:
        global _INTERACTION_OWNER
        self._final_render_pending = False
        if _INTERACTION_OWNER is self:
            _INTERACTION_OWNER = None
        self.interaction_finished.emit(self)

    def flush_deferred_render(self) -> None:
        delay = self._deferred_render_delay
        self._deferred_render_delay = None
        if delay is not None:
            self._timer.start(delay)

    def _render_interaction(self) -> None:
        if not self._interaction_active or not self._dirty:
            return
        if _RENDERING:
            # The in-flight native render pumps Qt events; its completion path will
            # schedule the next preview if newer camera input arrived meanwhile.
            return
        if is_busy():
            self._interaction_timer.start(50)
            return
        self.render_now(preview=True)

    def render_now(self, preview: bool = False) -> None:
        global _RENDERING
        # Serialize all viewports while OVITO's native renderer processes events.
        if _INTERACTION_OWNER is not None and _INTERACTION_OWNER is not self:
            self._deferred_render_delay = 0
            self._timer.stop()
            return
        # OVITO's renderer spins the Qt event loop internally; without this guard a
        # viewport timer can re-enter render_image and crash the native renderer.
        if _RENDERING or is_busy():
            if self._interaction_active:
                if not self._interaction_timer.isActive():
                    self._interaction_timer.start()
            else:
                self._timer.start(80)
            return
        if self.width() < 10 or self.height() < 10:
            return
        _RENDERING = True
        try:
            self._render_impl(preview=preview)
        finally:
            _RENDERING = False
        if self._interaction_active and self._dirty and not self._interaction_timer.isActive():
            self._interaction_timer.start(self._interaction_timer.interval())

    def _render_impl(self, preview: bool = False) -> None:
        dpr = min(max(1.0, self.devicePixelRatioF()), 1.75)
        scale = self._preview_scale if preview else 1.0
        render_dpr = dpr * scale
        w = max(64, int(self.width() * render_dpr))
        h = max(64, int(self.height() * render_dpr))
        revision = self._render_revision
        t0 = time.perf_counter()
        bg = tuple(float(x) for x in ovito.scene.render_settings.background_color[:3])
        try:
            with busy():
                img = self.vp.render_image(size=(w, h), renderer=self.renderer, background=bg)
            if img is not None and not img.isNull():
                img.setDevicePixelRatio(render_dpr)
                self._image = img
                self._error = ""
            else:
                self._error = "渲染器没有返回图像"
        except Exception as exc:  # noqa: BLE001
            self._image = None
            self._error = f"渲染失败: {exc}"
        self._last_ms = (time.perf_counter() - t0) * 1000.0
        if preview:
            if self._last_ms > 45.0:
                self._preview_scale = max(0.2, self._preview_scale * 0.75)
            elif self._last_ms < 20.0:
                self._preview_scale = min(0.5, self._preview_scale + 0.05)
        self._dirty = revision != self._render_revision
        self.rendered.emit(self._last_ms)
        self.update()
        if self._final_render_pending and not preview:
            self._finish_final_render()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.request_render(120)

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.fillRect(self.rect(), QtGui.QColor("#0b0d10"))
        if self._image is not None:
            # Low-resolution interaction previews are stretched to fill the viewport.
            p.drawImage(self.rect(), self._image)
        elif self.session.current is None:
            p.setPen(QtGui.QColor("#8a94a3"))
            p.setFont(QtGui.QFont("Segoe UI", 11))
            p.drawText(self.rect(), QtCore.Qt.AlignCenter,
                       "文件 → 打开 载入 LAMMPS / XYZ / VASP 等文件\n\n"
                       "左键拖动旋转 · 右键/中键拖动平移 · 滚轮缩放 · F 适配")
        else:
            p.setPen(QtGui.QColor("#8a94a3"))
            msg = self._error or "正在渲染…"
            p.drawText(self.rect(), QtCore.Qt.AlignCenter, msg)
        self._paint_overlay(p)
        self._paint_axes(p)
        p.end()

    def _paint_overlay(self, p: QtGui.QPainter):
        # OVITO style: plain white view name in the upper-left corner.
        if self.title:
            p.setFont(QtGui.QFont("Segoe UI", 9))
            p.setPen(QtGui.QColor("#ffffff"))
            p.drawText(8, 18, VIEW_TITLE_ZH.get(self.title, self.title))
        if self._error:
            p.setFont(QtGui.QFont("Segoe UI", 8))
            p.setPen(QtGui.QColor("#ff6666"))
            p.drawText(8, self.height() - 10, "⚠ 渲染错误")
        if self.active:
            p.setPen(QtGui.QPen(QtGui.QColor("#ffff00"), 2))
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))

    def _up(self):
        up = np.asarray(getattr(self.vp, "camera_up", np.array([0.0, 1.0, 0.0])), dtype=float)
        if np.linalg.norm(up) < 1e-9:
            d = _unit(self.vp.camera_dir)
            up = np.array([0.0, 0.0, 1.0]) if abs(float(d[2])) < 0.9 else np.array([0.0, 1.0, 0.0])
        return _unit(up)

    def _paint_axes(self, p: QtGui.QPainter):
        if self._image is None:
            return
        pos = _unit(self.vp.camera_pos)
        d = _unit(self.vp.camera_dir)
        up = self._up()
        right = _unit(np.cross(d, up))
        up2 = _unit(np.cross(right, d))
        origin = QtCore.QPointF(46, self.height() - 46)
        colors = {"X": QtGui.QColor("#ff5c5c"), "Y": QtGui.QColor("#5cd65c"), "Z": QtGui.QColor("#5c9cff")}
        for label, axis in (("X", np.array([1.0, 0, 0])), ("Y", np.array([0, 1.0, 0])), ("Z", np.array([0, 0, 1.0]))):
            sx = float(np.dot(axis, right))
            sy = -float(np.dot(axis, up2))
            end = QtCore.QPointF(origin.x() + sx * 28, origin.y() + sy * 28)
            p.setPen(QtGui.QPen(colors[label], 2))
            p.drawLine(origin, end)
            p.setPen(colors[label])
            p.setFont(QtGui.QFont("Segoe UI", 8, QtGui.QFont.Bold))
            p.drawText(end + QtCore.QPointF(2, -2), label)

    # ------------------------------------------------------------------ camera math
    def _center(self):
        try:
            c = np.asarray(self.vp.orbit_center, dtype=float)
            if np.all(np.isfinite(c)):
                return c
        except Exception:
            pass
        pos = np.asarray(self.vp.camera_pos, dtype=float)
        d = _unit(self.vp.camera_dir)
        return pos + d * max(1.0, np.linalg.norm(pos))

    def _pan_scale(self):
        pos = np.asarray(self.vp.camera_pos, dtype=float)
        dist = float(np.linalg.norm(pos - self._center()))
        if bool(self.vp.is_perspective_projection):
            return 2.0 * np.tan(float(self.vp.fov) / 2.0) * dist / max(1, self.height())
        return 2.0 * float(self.vp.fov) / max(1, self.height())

    def fit(self):
        try:
            self.vp.zoom_all()
            self._set_orbit_center(self._center())
        except Exception:
            pass
        self.request_render()

    def _set_orbit_center(self, center):
        """OVITO 3.16 exposes orbit_center read-only; ignore when unsupported."""
        try:
            self.vp.orbit_center = center
        except Exception:
            pass

    def set_isometric(self):
        """OVITO's default perspective camera looks from a cube corner."""
        center, radius = self._bounds()
        d = _unit(np.array([0.55, -1.0, 0.42]))
        self.vp.type = Viewport.Type.Perspective
        self.vp.camera_pos = center + d * max(radius * 3.0, 10.0)
        self.vp.camera_dir = -d
        self.vp.camera_up = np.array([0.0, 0.0, 1.0])
        self._set_orbit_center(center)
        self.vp.zoom_all()
        self.request_render()

    def orbit(self, dx: float, dy: float):
        if self._is_preset():
            self._ensure_free_camera()
        center = self._center()
        pos = np.asarray(self.vp.camera_pos, dtype=float)
        up = self._up()
        off = pos - center
        off = _rot(up, -dx * 0.0065) @ off
        right = _unit(np.cross(_unit(self.vp.camera_dir), up))
        off = _rot(right, -dy * 0.0065) @ off
        new_pos = center + off
        self.vp.camera_pos = new_pos
        self.vp.camera_dir = _unit(center - new_pos)
        self.vp.camera_up = up
        self.request_render(45)

    def pan(self, dx: float, dy: float):
        scale = self._pan_scale()
        pos = np.asarray(self.vp.camera_pos, dtype=float)
        d = _unit(self.vp.camera_dir)
        up = self._up()
        right = _unit(np.cross(d, up))
        delta = right * (-dx * scale) + up * (dy * scale)
        self.vp.camera_pos = pos + delta
        self._set_orbit_center(self._center() + delta)
        self.request_render(45)

    def zoom(self, steps: float):
        factor = float(np.exp(-steps * 0.0016))
        if bool(self.vp.is_perspective_projection):
            self.vp.fov = float(np.clip(float(self.vp.fov) * factor, 0.02, 2.8))
        else:
            self.vp.fov = float(np.clip(float(self.vp.fov) * factor, 0.05, 1e6))
        self.request_render(45)

    def _is_preset(self) -> bool:
        return self.vp.type in (Viewport.Type.Top, Viewport.Type.Bottom, Viewport.Type.Front,
                                Viewport.Type.Back, Viewport.Type.Left, Viewport.Type.Right)

    def _ensure_free_camera(self):
        if not self._is_preset():
            return
        pos = np.asarray(self.vp.camera_pos, dtype=float)
        c = self._center()
        dist = float(np.linalg.norm(pos - c))
        if not np.isfinite(dist) or dist < 1e-6:
            dist = 40.0
        d = _unit(self.vp.camera_dir)
        self.vp.type = Viewport.Type.Ortho
        self.vp.camera_pos = c - d * dist

    # ------------------------------------------------------------------ events
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()

    def mousePressEvent(self, event):
        self.activated.emit(self)
        self._last_pos = event.position()
        if event.button() == QtCore.Qt.LeftButton and not (event.modifiers() & QtCore.Qt.ShiftModifier):
            self._dragging = "orbit"
        elif event.button() in (QtCore.Qt.MiddleButton, QtCore.Qt.RightButton) or (
                event.button() == QtCore.Qt.LeftButton and event.modifiers() & QtCore.Qt.ShiftModifier):
            self._dragging = "pan"
        if self._dragging is not None:
            self._begin_interaction()

    def mouseMoveEvent(self, event):
        if self._dragging is None or self._last_pos is None:
            return
        delta = event.position() - self._last_pos
        self._last_pos = event.position()
        if self._dragging == "orbit":
            self.orbit(delta.x(), delta.y())
        else:
            self.pan(delta.x(), delta.y())

    def mouseReleaseEvent(self, event):
        self._dragging = None
        self._last_pos = None
        self._end_interaction()

    def focusOutEvent(self, event):
        if self._interaction_active:
            self._dragging = None
            self._last_pos = None
            self._end_interaction()
        super().focusOutEvent(event)

    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.pixelDelta().y()
        if delta:
            self._begin_interaction()
            self.zoom(delta)
            self._wheel_idle_timer.start()
        event.accept()

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_F:
            self.fit()
        elif event.key() == QtCore.Qt.Key_1:
            self.set_view("Front")
        elif event.key() == QtCore.Qt.Key_2:
            self.set_view("Top")
        elif event.key() == QtCore.Qt.Key_3:
            self.set_view("Left")
        else:
            super().keyPressEvent(event)

    # ------------------------------------------------------------------ presets
    def _bounds(self):
        center = self._center()
        radius = 40.0
        try:
            data = self.session.compute()
            if data is not None and data.particles is not None and data.particles.count:
                pos = np.asarray(data.particles.positions)
                lo, hi = pos.min(axis=0), pos.max(axis=0)
                center = (lo + hi) / 2.0
                radius = max(8.0, float(np.linalg.norm(hi - lo)) * 0.9)
            elif data is not None and data.cell is not None:
                radius = max(8.0, float(data.cell[:, :3].max()) * 1.5)
        except Exception:
            pass
        return center, radius

    def set_view(self, kind: str):
        center, radius = self._bounds()
        R = radius * 2.2
        table = {
            "Top": ((0, 0, R), (0, 0, -1), (0, 1, 0)),
            "Bottom": ((0, 0, -R), (0, 0, 1), (0, 1, 0)),
            "Front": ((0, -R, 0), (0, 1, 0), (0, 0, 1)),
            "Back": ((0, R, 0), (0, -1, 0), (0, 0, 1)),
            "Left": ((-R, 0, 0), (1, 0, 0), (0, 0, 1)),
            "Right": ((R, 0, 0), (-1, 0, 0), (0, 0, 1)),
        }
        if kind in table:
            off, direction, up = table[kind]
            self.vp.camera_pos = center + np.array(off, dtype=float)
            self.vp.camera_dir = np.array(direction, dtype=float)
            self.vp.camera_up = np.array(up, dtype=float)
            self.vp.type = Viewport.Type.Ortho
            self._set_orbit_center(center)
            self.vp.zoom_all()
        elif kind == "Perspective":
            self.vp.type = Viewport.Type.Perspective
            self._set_orbit_center(center)
            self.vp.zoom_all()
        elif kind == "Ortho":
            if bool(self.vp.is_perspective_projection):
                pos = np.asarray(self.vp.camera_pos, dtype=float)
                dist = float(np.linalg.norm(pos - center))
                self.vp.fov = float(np.tan(float(self.vp.fov) / 2.0) * dist)
            self.vp.type = Viewport.Type.Ortho
        self.request_render()
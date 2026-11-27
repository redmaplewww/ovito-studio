"""Smoke test for throttled low-resolution viewport interaction rendering."""
import os
import sys
import time

import ovito_studio  # noqa: F401 — preload stdlib modules before importing OVITO
from PySide6 import QtCore, QtGui, QtTest, QtWidgets

from ovito_studio.ui.main_window import MainWindow
from ovito_studio.ui import viewport_canvas as viewport_module


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window = MainWindow()
    window.load_path(os.path.abspath("testdata/fcc_traj.dump"))
    window.show()
    app.processEvents()
    canvas = window.grid.active

    # Record actual OVITO image dimensions and timings to verify preview quality.
    rendered_sizes = []
    render_times = []
    sibling_renders = {other: 0 for other in window.grid.canvases if other is not canvas}
    canvas.rendered.connect(lambda _ms: (
        rendered_sizes.append((canvas._image.width(), canvas._image.height(), bool(canvas._interaction_active))),
        render_times.append(time.perf_counter())))
    for other in window.grid.canvases:
        other._timer.stop()
        other._dirty = False
        if other is not canvas:
            other.rendered.connect(lambda _ms, view=other: sibling_renders.__setitem__(view, sibling_renders[view] + 1))
    app.processEvents()
    dpr = min(max(1.0, canvas.devicePixelRatioF()), 1.75)
    full_size = (int(canvas.width() * dpr), int(canvas.height() * dpr))

    canvas.render_now()
    for other in window.grid.canvases:
        if other is not canvas:
            other._timer.stop()
    rendered_sizes.clear()
    render_times.clear()
    QtTest.QTest.mousePress(canvas, QtCore.Qt.LeftButton, pos=QtCore.QPoint(120, 120))
    start = time.perf_counter()
    while time.perf_counter() - start < 0.8:
        QtTest.QTest.mouseMove(canvas, QtCore.QPoint(120 + int((time.perf_counter() - start) * 100), 140))
        app.processEvents()
        QtTest.QTest.qWait(2)
    preview_count = len(rendered_sizes)
    assert preview_count >= 3, f"expected live previews while dragging, got {preview_count}"
    assert viewport_module._INTERACTION_OWNER is canvas, "dragged viewport should own previews"
    assert all(count == 0 for count in sibling_renders.values()), (
        f"inactive views rendered during drag: {sibling_renders}")
    preview_sizes = [(w, h) for w, h, interacting in rendered_sizes[:preview_count] if interacting]
    assert preview_sizes, f"no interaction preview frames recorded: {rendered_sizes}"
    assert all(w <= full_size[0] * 0.6 and h <= full_size[1] * 0.6
               for w, h in preview_sizes), rendered_sizes

    QtTest.QTest.mouseRelease(canvas, QtCore.Qt.LeftButton, pos=QtCore.QPoint(165, 140))
    app.processEvents()
    QtTest.QTest.qWait(30)
    assert rendered_sizes[-1][:2] == full_size, f"expected final full-size render, got {rendered_sizes}"
    assert not canvas._interaction_active
    assert all(count == 0 for count in sibling_renders.values()), (
        f"inactive views rendered despite having unchanged cameras: {sibling_renders}")

    # Wheel bursts share the preview path and settle back to full quality.
    before_wheel = len(rendered_sizes)
    wheel_pos = QtCore.QPointF(200, 150)
    wheel_event = QtGui.QWheelEvent(
        wheel_pos, QtCore.QPointF(canvas.mapToGlobal(wheel_pos.toPoint())),
        QtCore.QPoint(), QtCore.QPoint(0, 120), QtCore.Qt.NoButton,
        QtCore.Qt.NoModifier, QtCore.Qt.ScrollUpdate, False)
    QtWidgets.QApplication.sendEvent(canvas, wheel_event)
    app.processEvents()
    QtTest.QTest.qWait(160)
    assert len(rendered_sizes) > before_wheel
    assert rendered_sizes[-1][:2] == full_size
    assert not canvas._interaction_active

    intervals = [b - a for a, b in zip(render_times, render_times[1:])]
    drag_intervals = intervals[:max(0, preview_count - 1)]
    mean_fps = (1.0 / (sum(drag_intervals) / len(drag_intervals))) if drag_intervals else 0.0
    print(f"PASS: {preview_count} previews at mean {mean_fps:.1f} fps; final size={rendered_sizes[-1]}")
    window.close()
    app.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())

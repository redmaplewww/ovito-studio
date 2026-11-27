"""Regression test for retaining and switching displayed pipelines."""
import os
import sys

import ovito_studio  # noqa: F401 — preload stdlib modules before importing OVITO
from PySide6 import QtCore, QtWidgets
from ovito.vis import OpenGLRenderer

from ovito_studio.core.guard import busy
from ovito_studio.ui.main_window import MainWindow


def _render_signature(viewport):
    with busy():
        image = viewport.render_image(
            size=(320, 240), renderer=OpenGLRenderer(), background=(0.0, 0.0, 0.0))
    assert image is not None and not image.isNull()
    return tuple(image.pixel(x, y) for y in range(8, 232, 8) for x in range(8, 312, 8))


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window = MainWindow()
    window.load_paths([
        os.path.abspath("testdata/fcc_traj.dump"),
        os.path.abspath("testdata/fcc108.xyz"),
    ])
    first, second = window.session.pipelines

    assert len(window.session.pipelines) == 2
    assert window.pipe_combo.count() == 2
    assert window.session.pipeline_path(first).endswith("fcc_traj.dump")
    assert window.session.pipeline_path(second).endswith("fcc108.xyz")
    assert first is not second

    def signatures():
        return tuple(_render_signature(canvas.vp) for canvas in window.grid.canvases)

    def set_visibility(visible):
        for pipe in (first, second):
            for canvas in window.grid.canvases:
                pipe.set_viewport_visibility(canvas.vp, pipe is visible)

    # The selected pipeline's automatic visibility must match that pipeline alone.
    window.pipe_combo.setCurrentIndex(0)
    assert window.session.current is first
    app.processEvents()
    first_selected = signatures()
    set_visibility(second)
    second_alone = signatures()
    set_visibility(first)
    first_alone = signatures()
    assert first_selected == first_alone, "first selection should show only the first pipeline"
    assert all(a != b for a, b in zip(first_alone, second_alone)), (
        "different pipelines should produce different rendered views")

    # Switch through the toolbar and validate the same rendering behavior.
    window.pipe_combo.setCurrentIndex(1)
    assert window.session.current is second
    app.processEvents()
    second_selected = signatures()
    set_visibility(second)
    second_alone = signatures()
    assert second_selected == second_alone, "second selection should show only the second pipeline"

    # Selecting from the command tree also switches the shared display selection.
    window.command_panel.rebuild()
    target = next(
        item for item in window.command_panel._walk()
        if (item.data(0, QtCore.Qt.UserRole) or (None, None))[0] == "pipe"
        and item.data(0, QtCore.Qt.UserRole)[1] is first
    )
    window.command_panel.tree.setCurrentItem(target)
    assert window.session.current is first
    assert len(window.session.pipelines) == 2
    assert window.session.pipelines[0] is first and window.session.pipelines[1] is second
    assert window.pipe_combo.count() == 2

    print("PASS: both pipelines stay loaded; display selection switches without replacement")
    window.close()
    app.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())

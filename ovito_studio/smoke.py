"""Headless self-check used to verify a frozen build (``OVITOStudio.exe --smoke``).

It exercises the parts that packaging is most likely to break: importing OVITO's
native plugins, computing a pipeline from a real file, offscreen rendering with a
CPU renderer, and exporting data.  No GUI is shown, no API is called.

    OVITOStudio.exe --smoke testdata\\fcc108.xyz out\\

Exit code 0 means every step succeeded; a JSON report is written to
``<outdir>\\smoke-report.json`` (stdout is unavailable in a windowed build).
"""
from __future__ import annotations

import json
import os
import sys
import time


def run(argv) -> int:
    if not argv:
        print("usage: --smoke <input-file> [outdir]", file=sys.stderr)
        return 2

    src = os.path.abspath(argv[0])
    outdir = os.path.abspath(argv[1]) if len(argv) > 1 else os.path.abspath("smoke-out")
    os.makedirs(outdir, exist_ok=True)

    # Must be set before QApplication is constructed.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    report = {
        "ok": False,
        "frozen": bool(getattr(sys, "frozen", False)),
        "python": sys.version.split()[0],
        "exe": sys.executable,
        "input": src,
        "steps": {},
    }
    steps = report["steps"]

    def step(name, fn):
        t = time.perf_counter()
        try:
            value = fn()
            steps[name] = {"ok": True, "seconds": round(time.perf_counter() - t, 2), "value": value}
            return value
        except Exception as exc:  # noqa: BLE001 - the report must capture failures
            steps[name] = {
                "ok": False,
                "seconds": round(time.perf_counter() - t, 2),
                "error": f"{type(exc).__name__}: {exc}",
            }
            raise

    try:
        def _qt():
            from PySide6 import QtWidgets

            app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
            report["qt_platform"] = app.platformName()
            return True

        step("qt", _qt)

        def _versions():
            import ovito

            try:
                from importlib.metadata import version

                ver = version("ovito")
            except Exception:
                ver = getattr(ovito, "__version__", "?")
            report["ovito"] = ver
            report["meipass"] = getattr(sys, "_MEIPASS", None)
            return ver

        step("versions", _versions)

        from ovito_studio.core.guard import busy
        from ovito_studio.core.session import Session

        session = Session()

        def _load():
            session.add_file(src)
            session.fit_view()
            return os.path.basename(src)

        step("load", _load)

        def _compute():
            data = session.compute()
            if data is None or data.particles is None:
                raise RuntimeError("pipeline produced no particles")
            count = int(data.particles.count)
            if count <= 0:
                raise RuntimeError("pipeline produced an empty particle set")
            report["particles"] = count
            return count

        step("compute", _compute)

        def _render_tachyon():
            from ovito.vis import TachyonRenderer

            path = os.path.join(outdir, "render-tachyon.png")
            with busy():
                image = session.viewport.render_image(
                    size=(400, 300), renderer=TachyonRenderer(), background=(0, 0, 0)
                )
            if not image.save(path):
                raise RuntimeError("image.save() failed")
            report["render"] = path
            return os.path.getsize(path)

        step("render_tachyon", _render_tachyon)

        def _render_gl():
            from ovito.vis import OpenGLRenderer

            path = os.path.join(outdir, "render-opengl.png")
            with busy():
                image = session.viewport.render_image(
                    size=(320, 240), renderer=OpenGLRenderer(), background=(0, 0, 0)
                )
            if not image.save(path):
                raise RuntimeError("image.save() failed")
            return os.path.getsize(path)

        step("render_opengl", _render_gl)

        def _export():
            path = os.path.join(outdir, "exported.xyz")
            session.export(path, "xyz")
            size = os.path.getsize(path)
            if size == 0:
                raise RuntimeError("export produced an empty file")
            return size

        step("export_xyz", _export)

        report["ok"] = True
        return 0
    except Exception as exc:  # noqa: BLE001
        report["error"] = f"{type(exc).__name__}: {exc}"
        return 1
    finally:
        try:
            path = os.path.join(outdir, "smoke-report.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(report, fh, indent=2, ensure_ascii=False)
        except Exception:
            pass
        print(json.dumps(report, ensure_ascii=False))

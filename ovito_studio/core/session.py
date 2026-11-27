"""Application session: owns the OVITO scene, current selection, frame and cache."""
from __future__ import annotations

import os
from typing import Any, List, Optional

import numpy as np

import ovito
from ovito.io import import_file, export_file
from ovito.pipeline import Pipeline
from PySide6 import QtCore

from .guard import rendering_guard


class Session(QtCore.QObject):
    """Thin controller around ``ovito.scene`` shared by all panels."""

    pipelines_changed = QtCore.Signal()
    selection_changed = QtCore.Signal()
    data_changed = QtCore.Signal()
    frame_changed = QtCore.Signal(int)
    status_message = QtCore.Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.scene = ovito.scene
        self.scene.render_settings.background_color = (0.075, 0.086, 0.105)
        self.viewport = ovito.vis.Viewport(type=ovito.vis.Viewport.Type.Perspective)
        try:
            self.viewport.scene = self.scene.scene_root
        except Exception:
            pass  # Viewport() already targets the global scene
        self._current: Optional[Pipeline] = None
        self._mod_index: Optional[int] = None
        self._cache: dict = {}
        self._version = 0
        self._paths = {}
        self._computing = False

    # ------------------------------------------------------------------ pipelines
    @property
    def pipelines(self) -> List[Pipeline]:
        return list(self.scene.pipelines)

    @property
    def current(self) -> Optional[Pipeline]:
        pipes = self.pipelines
        if self._current is None or not any(p is self._current for p in pipes):
            self._current = pipes[0] if pipes else None
        return self._current

    @property
    def current_modifier_index(self) -> Optional[int]:
        return self._mod_index

    @property
    def current_modifier(self):
        pipe = self.current
        if pipe is None or self._mod_index is None:
            return None
        try:
            return pipe.modifiers[self._mod_index]
        except Exception:
            return None

    def set_current(self, pipe: Optional[Pipeline], mod_index: Optional[int] = None) -> None:
        if pipe is self._current and mod_index == self._mod_index:
            return
        self._current = pipe
        self._mod_index = mod_index
        self.selection_changed.emit()

    @rendering_guard
    def add_file(self, path: str, **kwargs) -> Pipeline:
        pipe = import_file(os.path.abspath(path), **kwargs)
        pipe.add_to_scene()
        self._paths[id(pipe)] = os.path.abspath(path)
        self.apply_view_defaults(pipe)
        self._current = pipe
        self._mod_index = None
        self.invalidate()
        self.pipelines_changed.emit()
        self.selection_changed.emit()
        self.fit_view()
        return pipe

    @rendering_guard
    def new_scene(self) -> None:
        self._paths.clear()
        for pipe in self.pipelines:
            pipe.remove_from_scene()
        self._current = None
        self._mod_index = None
        self.invalidate()
        self.pipelines_changed.emit()
        self.selection_changed.emit()

    @rendering_guard
    def remove_pipeline(self, pipe: Pipeline) -> None:
        self._paths.pop(id(pipe), None)
        try:
            pipe.remove_from_scene()
        except Exception:
            pass
        if self._current is pipe:
            self._current = None
            self._mod_index = None
        self.invalidate()
        self.pipelines_changed.emit()
        self.selection_changed.emit()

    @staticmethod
    def apply_view_defaults(pipe: Pipeline) -> None:
        """OVITO Basic draws the simulation cell in white; the module default is black."""
        try:
            for vis in pipe.vis_elements:
                if type(vis).__name__ == "SimulationCellVis":
                    vis.rendering_color = (1.0, 1.0, 1.0)
        except Exception:
            pass

    def pipeline_label(self, pipe: Pipeline) -> str:
        path = self._paths.get(id(pipe))
        if not path:
            try:
                path = getattr(pipe.source, 'filepath', None)
            except Exception:
                path = None
        name = os.path.basename(str(path)) if path else 'Pipeline'
        try:
            title = pipe.source.object_title or ''
        except Exception:
            title = ''
        if title:
            return title
        return name

    def pipeline_path(self, pipe: Pipeline) -> str:
        path = self._paths.get(id(pipe))
        if not path:
            try:
                path = getattr(pipe.source, 'filepath', None)
            except Exception:
                path = None
        return str(path) if path else ''

    # ------------------------------------------------------------------ modifiers
    @rendering_guard
    def append_modifier(self, cls: type):
        pipe = self.current
        if pipe is None:
            self.status_message.emit("请先打开一个数据文件（File → Open）")
            return None
        mod = cls()
        if type(mod).__name__ in ("PythonScriptModifier", "PythonModifier"):
            try:
                if not str(getattr(mod, "script", "")).strip():
                    mod.script = (
                        "from ovito.data import *\n\n"
                        "def modify(frame, data):\n"
                        "    pass\n"
                    )
            except Exception:
                pass
        pipe.modifiers.append(mod)
        self._mod_index = len(pipe.modifiers) - 1
        self.invalidate()
        self.pipelines_changed.emit()
        self.selection_changed.emit()
        return mod

    @rendering_guard
    def remove_modifier(self, index: Optional[int] = None) -> None:
        pipe = self.current
        idx = self._mod_index if index is None else index
        if pipe is None or idx is None:
            return
        try:
            pipe.modifiers.remove(pipe.modifiers[idx])
        except Exception:
            return
        self._mod_index = None
        self.invalidate()
        self.pipelines_changed.emit()
        self.selection_changed.emit()

    @rendering_guard
    def move_modifier(self, delta: int) -> None:
        pipe, idx = self.current, self._mod_index
        if pipe is None or idx is None:
            return
        new = idx + delta
        if not (0 <= new < len(pipe.modifiers)):
            return
        mods = list(pipe.modifiers)
        mods[idx], mods[new] = mods[new], mods[idx]
        pipe.modifiers.clear()
        pipe.modifiers.extend(mods)
        self._mod_index = new
        self.invalidate()
        self.pipelines_changed.emit()
        self.selection_changed.emit()

    def toggle_modifier(self, index: int) -> None:
        pipe = self.current
        if pipe is None:
            return
        try:
            mod = pipe.modifiers[index]
            mod.enabled = not mod.enabled
        except Exception:
            return
        self.invalidate()

    @rendering_guard
    def duplicate_modifier(self) -> None:
        pipe, idx, mod = self.current, self._mod_index, self.current_modifier
        if pipe is None or idx is None or mod is None:
            return
        import copy
        try:
            clone = copy.deepcopy(mod)
        except Exception:
            clone = type(mod)()
        pipe.modifiers.insert(idx + 1, clone)
        self._mod_index = idx + 1
        self.invalidate()
        self.pipelines_changed.emit()
        self.selection_changed.emit()

    # ------------------------------------------------------------------ data/frame
    def invalidate(self) -> None:
        self._version += 1
        self._cache.clear()
        self.data_changed.emit()

    def num_frames(self, pipe: Optional[Pipeline] = None) -> int:
        pipe = pipe or self.current
        if pipe is None:
            return 1
        try:
            return max(1, int(pipe.num_frames))
        except Exception:
            return 1

    @property
    def frame(self) -> int:
        return int(self.scene.anim.current_frame)

    @rendering_guard
    def set_frame(self, frame: int) -> None:
        n = self.num_frames()
        frame = max(0, min(int(frame), n - 1))
        self.scene.anim.current_frame = frame
        self.frame_changed.emit(frame)

    @rendering_guard
    def compute(self, pipe: Optional[Pipeline] = None, frame: Optional[int] = None) -> Any:
        pipe = pipe or self.current
        if pipe is None:
            return None
        frame = self.frame if frame is None else frame
        key = (id(pipe), frame, self._version)
        if key in self._cache:
            return self._cache[key]
        if self._computing:
            return None
        self._computing = True
        try:
            data = pipe.compute(frame)
            self._cache[key] = data
            return data
        finally:
            self._computing = False

    def property_names(self) -> List[str]:
        try:
            data = self.compute()
            if data is not None and data.particles is not None:
                return list(data.particles.keys())
        except Exception:
            pass
        return []

    # ------------------------------------------------------------------ scene IO
    @rendering_guard
    def save_session(self, path: str) -> None:
        self.scene.save(path)

    @rendering_guard
    def load_session(self, path: str) -> None:
        self.scene.load(path)
        for pipe in self.pipelines:
            self.apply_view_defaults(pipe)
        self._current = None
        self._mod_index = None
        self.invalidate()
        self.pipelines_changed.emit()
        self.selection_changed.emit()
        self.fit_view()

    @rendering_guard
    def export(self, path: str, fmt: str) -> None:
        data = self.compute()
        if data is None:
            raise RuntimeError("No data to export")
        kwargs = {}
        keys = list(data.particles.keys()) if data.particles is not None else []
        if fmt in ("xyz", "extxyz"):
            cols = [k for k in ("Particle Type", "Position") if k in keys]
            kwargs["columns"] = cols or (["Position"] if "Position" in keys else keys[:2])
        elif fmt == "lammps/dump":
            cols = [k for k in ("Particle Identifier", "Particle Type", "Position") if k in keys]
            kwargs["columns"] = cols or keys[:3]
        export_file(data, path, fmt, **kwargs)

    # ------------------------------------------------------------------ view
    def fit_view(self) -> None:
        try:
            self.viewport.zoom_all()
        except Exception:
            pass
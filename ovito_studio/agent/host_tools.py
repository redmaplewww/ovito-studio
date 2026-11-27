"""Allowlisted, JSON-safe tools that bridge Pi requests to the Qt host."""
from __future__ import annotations

import json
import math
import os
from typing import Any

import numpy as np
from PySide6 import QtCore

from ..core.reflect import describe_object
from ..core.registry import MODIFIER_META

MAX_PARAMS = 40
ALLOWED_VIEWS = ("Top", "Front", "Left", "Right", "Back", "Bottom", "Perspective", "Ortho")


class HostToolError(ValueError):
    pass


def _is_script_modifier(mod: Any) -> bool:
    # A script modifier executes arbitrary Python during pipeline evaluation; the
    # agent may neither edit it nor toggle it (enabling would execute the script).
    return type(mod).__name__ in ("PythonScriptModifier", "PythonModifier")


def _plain(value: Any, depth: int = 0) -> Any:
    if depth > 8:
        return "<depth limit>"
    if value is None or isinstance(value, (str, bool, int)):
        return value if not isinstance(value, str) or len(value) <= 4096 else value[:4096] + "…"
    if isinstance(value, (float, np.floating)):
        value = float(value)
        return value if math.isfinite(value) else str(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, np.ndarray):
        if value.size > 128:
            return {"shape": list(value.shape), "dtype": str(value.dtype), "sample": _plain(value.ravel()[:16], depth + 1)}
        return _plain(value.tolist(), depth + 1)
    if isinstance(value, dict):
        return {str(k)[:128]: _plain(v, depth + 1) for k, v in list(value.items())[:128]}
    if isinstance(value, (list, tuple)):
        return [_plain(v, depth + 1) for v in value[:128]]
    try:
        return str(value)[:1024]
    except Exception:
        return f"<{type(value).__name__}>"


def _resolve_enum(param, raw):
    if not param.enum_members:
        return raw
    for name, member in param.enum_members.items():
        if str(name).casefold() == str(raw).casefold():
            return member
    raise HostToolError(f"Unknown value for {param.name}: {raw!r}; choose one of {list(param.enum_members)}")


def _set_param(obj, name: str, raw: Any) -> None:
    if not isinstance(name, str) or not name or len(name) > 100:
        raise HostToolError("Parameter name is invalid")
    params = {p.name: p for p in describe_object(obj, depth=0)}
    param = params.get(name)
    if param is None or not param.writable or param.kind in ("readonly", "collection"):
        raise HostToolError(f"Parameter is not editable: {name}")
    if param.kind == "object":
        if not isinstance(raw, dict) or len(raw) > MAX_PARAMS:
            raise HostToolError("Nested parameter values must be an object")
        child_params = {p.name: p for p in param.children}
        for child_name, child_value in raw.items():
            child = child_params.get(child_name)
            if child is None or not child.writable or child.kind in ("readonly", "collection", "object"):
                raise HostToolError(f"Nested parameter is not editable: {child_name}")
            _assign_value(child, child_value)
        return
    _assign_value(param, raw)


def _assign_value(param, raw):
    kind = param.kind
    if kind == "bool":
        if not isinstance(raw, bool):
            raise HostToolError(f"{param.name} expects a boolean")
        value = raw
    elif kind == "int":
        if isinstance(raw, bool) or not isinstance(raw, (int, float)) or int(raw) != raw:
            raise HostToolError(f"{param.name} expects an integer")
        value = int(raw)
    elif kind == "float":
        if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(float(raw)):
            raise HostToolError(f"{param.name} expects a finite number")
        value = float(raw)
    elif kind == "str":
        if not isinstance(raw, str) or len(raw) > 4096:
            raise HostToolError(f"{param.name} expects a string (max 4096 characters)")
        value = raw
    elif kind in ("vec3", "vec3i", "color"):
        if not isinstance(raw, (list, tuple)) or len(raw) != 3:
            raise HostToolError(f"{param.name} expects exactly three numbers")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) for v in raw):
            raise HostToolError(f"{param.name} vector values must be finite numbers")
        if kind == "vec3i":
            if any(int(v) != v for v in raw):
                raise HostToolError(f"{param.name} expects integer components")
            value = tuple(int(v) for v in raw)
        else:
            value = tuple(float(v) for v in raw)
    elif kind == "enum":
        value = _resolve_enum(param, raw)
    else:
        raise HostToolError(f"Unsupported parameter kind: {kind}")
    try:
        setattr(param.obj, param.name, value)
        param.obj.notify_object_changed()
    except Exception as exc:
        raise HostToolError(f"Cannot set {param.name}: {exc}") from exc


def _first_peak(x: np.ndarray, y: np.ndarray):
    for i in range(1, len(y) - 1):
        if x[i] > 0 and y[i] >= y[i - 1] and y[i] >= y[i + 1] and y[i] > 0:
            return {"x": round(float(x[i]), 6), "y": round(float(y[i]), 6)}
    return None


class HostTools(QtCore.QObject):
    """Executes the fixed host allowlist on the GUI thread.

    Mutating requests are queued for GUI approval. The returned Future-like
    callback is completed only after the user accepts or rejects the request.
    """
    request_approval = QtCore.Signal(str, object, object)
    action_recorded = QtCore.Signal(str, object)
    # name, result, is_error, message — used by the UI to finish tool pills.
    tool_completed = QtCore.Signal(str, object, bool, str)

    def __init__(self, session, grid, parent=None):
        super().__init__(parent)
        self.session = session
        self.grid = grid
        self._approvals: dict[str, Any] = {}

    @staticmethod
    def is_mutating(name: str) -> bool:
        return name in {"add_modifier", "set_modifier_parameter", "toggle_modifier", "move_modifier",
                        "set_frame", "set_view", "fit_view"}

    def dispatch(self, name: str, arguments: Any, request_id: str, reply) -> None:
        """Validate and execute one request; *reply* emits its NDJSON result."""
        if name not in {"get_scene_summary", "get_particle_summary", "get_property_counts", "get_tables",
                        "list_modifiers", "list_modifiers_catalog",
                        "add_modifier", "set_modifier_parameter", "toggle_modifier", "move_modifier",
                        "set_frame", "set_view", "fit_view"}:
            message = f"Tool is not available: {name}"
            reply(request_id, error=message)
            self.tool_completed.emit(name, None, True, message)
            return
        if not isinstance(arguments, dict) or len(arguments) > MAX_PARAMS:
            message = "Tool arguments must be a small JSON object"
            reply(request_id, error=message)
            self.tool_completed.emit(name, None, True, message)
            return
        if self.is_mutating(name):
            self._approvals[request_id] = (name, arguments, reply)
            self.request_approval.emit(request_id, name, arguments)
            return
        try:
            result = self._execute(name, arguments)
            reply(request_id, result=result)
            self.tool_completed.emit(name, result, False, "")
        except Exception as exc:  # noqa: BLE001
            message = str(exc)[:2000]
            reply(request_id, error=message)
            self.tool_completed.emit(name, None, True, message)

    def approve(self, request_id: str, accepted: bool) -> None:
        pending = self._approvals.pop(request_id, None)
        if pending is None:
            return
        name, arguments, reply = pending
        if not accepted:
            message = "User declined the requested OVITO operation"
            reply(request_id, error=message)
            self.tool_completed.emit(name, None, True, message)
            return
        try:
            result = self._execute(name, arguments)
            self.action_recorded.emit(name, arguments)
            reply(request_id, result=result)
            self.tool_completed.emit(name, result, False, "")
        except Exception as exc:  # noqa: BLE001
            message = str(exc)[:2000]
            reply(request_id, error=message)
            self.tool_completed.emit(name, None, True, message)

    def cancel(self, request_id: str) -> None:
        pending = self._approvals.pop(request_id, None)
        if pending:
            name, _arguments, reply = pending
            message = "Operation cancelled"
            reply(request_id, error=message)
            self.tool_completed.emit(name, None, True, message)

    def cancel_all(self) -> None:
        for request_id in list(self._approvals):
            self.cancel(request_id)

    def _pipeline(self, index: Any = None):
        pipes = self.session.pipelines
        if not pipes:
            raise HostToolError("No data pipeline is open")
        if index is None:
            pipe = self.session.current
        elif isinstance(index, int) and not isinstance(index, bool) and 0 <= index < len(pipes):
            pipe = pipes[index]
        else:
            raise HostToolError("pipeline_index is outside the available range")
        if pipe not in pipes:
            raise HostToolError("The selected pipeline is no longer available")
        return pipe

    def _execute(self, name: str, args: dict) -> dict:
        session = self.session
        if name == "get_scene_summary":
            pipes = session.pipelines
            return {
                "pipeline_count": len(pipes),
                "current_pipeline": next((i for i, p in enumerate(pipes) if p is session.current), None),
                "frame": session.frame,
                "pipelines": [{"index": i, "label": session.pipeline_label(p),
                               "file": os.path.basename(session.pipeline_path(p)) if session.pipeline_path(p) else "",
                               "frames": session.num_frames(p), "modifier_count": len(p.modifiers),
                               "selected": p is session.current}
                              for i, p in enumerate(pipes)],
                "views": [c.title for c in self.grid.canvases],
            }
        if name == "get_particle_summary":
            pipe = self._pipeline(args.get("pipeline_index"))
            frame = args.get("frame", session.frame)
            if isinstance(frame, bool) or not isinstance(frame, int) or not 0 <= frame < session.num_frames(pipe):
                raise HostToolError("frame is outside the selected pipeline range")
            data = session.compute(pipe, frame)
            if data is None:
                raise HostToolError("No computed data is available")
            particle_count = data.particles.count if data.particles is not None else 0
            props = []
            if data.particles is not None:
                for key in list(data.particles.keys())[:80]:
                    try:
                        arr = np.asarray(data.particles[key][...])
                        values = {"name": str(key), "shape": list(arr.shape), "dtype": str(arr.dtype)}
                        if arr.size and arr.dtype.kind in "iuf":
                            finite = arr[np.isfinite(arr)] if arr.dtype.kind == "f" else arr
                            if finite.size:
                                values.update(min=_plain(finite.min()), max=_plain(finite.max()), mean=_plain(finite.mean()))
                        props.append(values)
                    except Exception:
                        props.append({"name": str(key), "unavailable": True})
            attrs = _plain(dict(data.attributes))
            cell = _plain(np.asarray(data.cell)) if getattr(data, "cell", None) is not None else None
            return {"pipeline": session.pipeline_label(pipe), "frame": frame, "particle_count": particle_count,
                    "properties": props, "attributes": attrs, "cell": cell}
        if name == "get_property_counts":
            pipe = self._pipeline(args.get("pipeline_index"))
            frame = args.get("frame", session.frame)
            if isinstance(frame, bool) or not isinstance(frame, int) or not 0 <= frame < session.num_frames(pipe):
                raise HostToolError("frame is outside the selected pipeline range")
            data = session.compute(pipe, frame)
            if data is None or data.particles is None:
                raise HostToolError("No particle data is available")
            prop_name = args.get("property")
            if not isinstance(prop_name, str) or prop_name not in data.particles.keys():
                raise HostToolError(f"Unknown particle property; choose one of {list(data.particles.keys())[:40]}")
            arr = np.asarray(data.particles[prop_name][...])
            if arr.ndim != 1:
                raise HostToolError("Only scalar particle properties can be counted")
            if arr.dtype.kind == "f":
                if not np.isfinite(arr).all() or not np.allclose(arr, np.round(arr)):
                    raise HostToolError("Property is not integer-valued")
                arr = np.round(arr).astype(np.int64)
            elif arr.dtype.kind not in "iub":
                raise HostToolError("Property is not numeric/integer")
            max_unique = args.get("max_unique", 16)
            if isinstance(max_unique, bool) or not isinstance(max_unique, int) or not 1 <= max_unique <= 32:
                raise HostToolError("max_unique must be an integer between 1 and 32")
            values, counts = np.unique(arr, return_counts=True)
            names = {}
            try:
                for particle_type in data.particles[prop_name].types:
                    tid = getattr(particle_type, "id", getattr(particle_type, "identifier", None))
                    if tid is not None:
                        names[int(tid)] = str(getattr(particle_type, "name", "") or "")
            except Exception:
                pass
            order = np.argsort(-counts)
            entries = []
            for index in order[:max_unique]:
                value = int(values[index])
                entries.append({"value": value, "name": names.get(value, ""),
                                "count": int(counts[index]),
                                "fraction": round(float(counts[index]) / float(arr.size), 6)})
            if len(order) > max_unique:
                rest = int(counts[order[max_unique:]].sum())
                entries.append({"value": "other", "name": "", "count": rest,
                                "fraction": round(float(rest) / float(arr.size), 6)})
            return {"pipeline": session.pipeline_label(pipe), "frame": frame,
                    "property": prop_name, "total": int(arr.size), "counts": entries}
        if name == "get_tables":
            pipe = self._pipeline(args.get("pipeline_index"))
            frame = args.get("frame", session.frame)
            if isinstance(frame, bool) or not isinstance(frame, int) or not 0 <= frame < session.num_frames(pipe):
                raise HostToolError("frame is outside the selected pipeline range")
            data = session.compute(pipe, frame)
            if data is None or data.tables is None:
                raise HostToolError("No computed tables are available")
            available = list(data.tables.keys())
            requested = args.get("name")
            if requested is not None:
                if not isinstance(requested, str) or requested not in available:
                    raise HostToolError(f"Unknown table; available tables: {available[:40]}")
            output = []
            for table_name in ([requested] if requested else available[:20]):
                table = data.tables[table_name]
                try:
                    xy = np.asarray(table.xy(), dtype=float)
                    if xy.ndim != 2 or xy.shape[1] < 2:
                        continue
                    x = xy[:, 0].ravel()
                    columns = xy[:, 1:]
                    try:
                        y = np.asarray(table.y, dtype=float)
                        if y.ndim >= 1 and y.shape[0] == len(x):
                            columns = y.reshape(len(x), -1)
                    except Exception:
                        pass
                except Exception:
                    continue
                if not len(x):
                    continue
                if columns.shape[0] != len(x):
                    continue
                summaries = []
                for column in range(columns.shape[1]):
                    values = columns[:, column]
                    finite = values[np.isfinite(values)]
                    summaries.append({
                        "column": column,
                        "min": round(float(finite.min()), 6) if finite.size else None,
                        "max": round(float(finite.max()), 6) if finite.size else None,
                        "mean": round(float(finite.mean()), 6) if finite.size else None,
                        "first_peak": _first_peak(x, values),
                    })
                entry = {
                    "name": table_name,
                    "points": int(len(x)),
                    "x_min": round(float(x.min()), 6),
                    "x_max": round(float(x.max()), 6),
                    "x_label": str(getattr(table, "axis_label_x", "") or ""),
                    "y_label": str(getattr(table, "axis_label_y", "") or ""),
                    "columns": summaries,
                }
                if requested:
                    picks = np.linspace(0, len(x) - 1, min(32, len(x)), dtype=int)
                    entry["sample"] = [
                        [round(float(x[i]), 6)] + [round(float(columns[i, c]), 6) for c in range(columns.shape[1])]
                        for i in picks
                    ]
                output.append(entry)
            return {"pipeline": session.pipeline_label(pipe), "frame": frame,
                    "tables": output, "table_names": available[:40]}
        if name == "list_modifiers":
            pipe = self._pipeline(args.get("pipeline_index"))
            return {"pipeline": session.pipeline_label(pipe), "modifiers": [
                {"index": i, "class": type(mod).__name__, "title": _plain(getattr(mod, "object_title", type(mod).__name__)),
                 "enabled": bool(getattr(mod, "enabled", True)),
                 "editable": not _is_script_modifier(mod),
                 "parameters": [] if _is_script_modifier(mod) else
                 [{"name": p.name, "kind": p.kind, "value": _plain(p.value), "writable": p.writable,
                   "choices": list(p.enum_members)}
                  for p in describe_object(mod) if p.kind != "readonly"]}
                for i, mod in enumerate(pipe.modifiers)]}
        if name == "list_modifiers_catalog":
            return {"modifiers": [{"class": cls, "category": category, "description": description}
                                   for cls, (category, description) in MODIFIER_META.items()
                                   if cls != "PythonScriptModifier"]}
        if name == "set_frame":
            frame = args.get("frame")
            if isinstance(frame, bool) or not isinstance(frame, int):
                raise HostToolError("frame must be an integer")
            session.set_frame(frame)
            self.grid.request_render(30)
            return {"frame": session.frame}
        if name == "set_view":
            view = args.get("view")
            if view not in ALLOWED_VIEWS:
                raise HostToolError(f"view must be one of {ALLOWED_VIEWS}")
            self.grid.set_view(view)
            return {"view": view}
        if name == "fit_view":
            self.grid.fit()
            return {"view": self.grid.active.title, "fitted": True}
        if name == "add_modifier":
            cls_name = args.get("modifier_class")
            allowed = {key for key in MODIFIER_META if key != "PythonScriptModifier"}
            if cls_name not in allowed:
                raise HostToolError("Modifier is not in the safe catalogue")
            import ovito.modifiers as M
            cls = getattr(M, cls_name, None)
            if not isinstance(cls, type):
                raise HostToolError("Modifier class is unavailable")
            mod = session.append_modifier(cls)
            if mod is None:
                raise HostToolError("No active pipeline")
            return {"index": len(session.current.modifiers) - 1, "class": cls_name}
        if name == "set_modifier_parameter":
            pipe = self._pipeline(args.get("pipeline_index"))
            index = args.get("modifier_index")
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(pipe.modifiers):
                raise HostToolError("modifier_index is outside the stack")
            if _is_script_modifier(pipe.modifiers[index]):
                raise HostToolError("Python script modifiers cannot be edited by the agent")
            parameter = args.get("parameter")
            if not isinstance(parameter, str):
                raise HostToolError("parameter must be a string")
            _set_param(pipe.modifiers[index], parameter, args.get("value"))
            session.invalidate()
            self.grid.request_render(60)
            return {"updated": parameter, "modifier_index": index}
        if name == "toggle_modifier":
            pipe = self._pipeline(args.get("pipeline_index"))
            index = args.get("modifier_index")
            enabled = args.get("enabled")
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(pipe.modifiers):
                raise HostToolError("modifier_index is outside the stack")
            if _is_script_modifier(pipe.modifiers[index]):
                raise HostToolError("Python script modifiers cannot be toggled by the agent")
            if not isinstance(enabled, bool):
                raise HostToolError("enabled must be a boolean")
            pipe.modifiers[index].enabled = enabled
            session.invalidate()
            return {"modifier_index": index, "enabled": enabled}
        if name == "move_modifier":
            pipe = self._pipeline(args.get("pipeline_index"))
            index = args.get("modifier_index")
            direction = args.get("direction")
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(pipe.modifiers):
                raise HostToolError("modifier_index is outside the stack")
            if direction not in ("up", "down"):
                raise HostToolError("direction must be 'up' or 'down'")
            target = index + (-1 if direction == "up" else 1)
            if not 0 <= target < len(pipe.modifiers):
                raise HostToolError("Modifier is already at the requested end")
            if pipe is not session.current:
                session.set_current(pipe)
            session.set_current(pipe, index)
            session.move_modifier(-1 if direction == "up" else 1)
            return {"modifier_index": target}
        if name == "export_data":
            raise HostToolError("Export is not remotely callable")
        raise HostToolError("Unavailable operation")


def describe_request(tool: str, args: dict) -> str:
    pipeline = args.get("pipeline_index")
    where = f"（管线 #{pipeline}）" if pipeline is not None else "（当前 Display 管线）"
    if tool == "add_modifier":
        return f"向当前管线添加修改器 {args.get('modifier_class')}"
    if tool == "set_modifier_parameter":
        value = json.dumps(args.get("value"), ensure_ascii=False)
        return f"把修改器 #{args.get('modifier_index')} 的参数 {args.get('parameter')} 设为 {value}{where}"
    if tool == "toggle_modifier":
        state = "启用" if args.get("enabled") else "停用"
        return f"{state}修改器 #{args.get('modifier_index')}{where}"
    if tool == "move_modifier":
        direction = "上移" if args.get("direction") == "up" else "下移"
        return f"{direction}修改器 #{args.get('modifier_index')}{where}"
    if tool == "set_frame":
        return f"切换到第 {args.get('frame')} 帧"
    if tool == "set_view":
        views = {"Top": "顶视图", "Front": "前视图", "Left": "左视图", "Right": "右视图",
                 "Back": "后视图", "Bottom": "底视图", "Perspective": "透视图", "Ortho": "正交视图"}
        return f"把活动视口切换为{views.get(args.get('view'), args.get('view'))}"
    if tool == "fit_view":
        return "将当前数据适配到活动视口"
    return f"请求 {tool}：{json.dumps(args, ensure_ascii=False)}"

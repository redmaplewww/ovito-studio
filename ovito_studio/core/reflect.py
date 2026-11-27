"""Reflection layer turning OVITO pybind11 objects into UI-editable parameter specs.

OVITO 3.16 dropped the ``traits`` based parameter system; modifier settings are plain
pybind11 properties.  This module inspects those properties, their docstrings
(which carry ``:Default:`` values) and value types, and produces a neutral
description that the Qt editor can render generically.  That is what lets the
GUI expose all modifiers without hand-writing 72 parameter panels.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from ovito.pipeline import Modifier

# Attributes inherited from the pybind base classes that are not user parameters.
_BASE_ATTRS = set(dir(Modifier)) | {
    "_ovito_class", "_pybind11_conduit_v1_", "create_modification_node",
    "get_modification_nodes", "initialize_modifier", "notify_object_changed",
    "object_title", "some_modification_node", "_copy_initial_parameters_to_object",
    "title",
}

_DEFAULT_RE = re.compile(r":Default:\s*``(.*?)``", re.S)


@dataclass
class Param:
    """One editable (or read-only) property of an OVITO object."""

    name: str
    kind: str                      # bool|int|float|str|enum|vec3|vec3i|color|object|collection|readonly
    value: Any
    default: Any = None
    doc: str = ""
    summary: str = ""
    enum_members: Dict[str, Any] = field(default_factory=dict)
    children: List["Param"] = field(default_factory=list)
    obj: Any = None                # owner object, for nested params
    writable: bool = True

    @property
    def has_default(self) -> bool:
        return self.default is not None


def _doc_of(cls: type, name: str) -> str:
    try:
        desc = getattr(cls, name, None)
        return (getattr(desc, "__doc__", None) or "").strip()
    except Exception:
        return ""


def _summary_of(doc: str) -> str:
    for line in doc.splitlines():
        line = line.strip()
        if not line or line.startswith(":") or ") ->" in line or line.endswith("()"):
            continue
        return line[:220]
    return ""


def _raw_default(doc: str) -> Optional[str]:
    m = _DEFAULT_RE.search(doc or "")
    return m.group(1).strip() if m else None


def _coerce_default(raw: Optional[str], value: Any) -> Any:
    if raw is None:
        return None
    low = raw.lower()
    if isinstance(value, bool):
        return low in ("true", "1", "yes", "on")
    if isinstance(value, str):
        return raw.strip("'\"")
    if isinstance(value, enum_cls := type(value)) and hasattr(value, "name"):
        for name, member in enum_cls.__members__.items():
            if name.lower() == low:
                return member
        return None
    try:
        if isinstance(value, (int, np.integer)):
            return int(float(raw))
    except Exception:
        return None
    try:
        if isinstance(value, (float, np.floating)):
            return float(raw)
    except Exception:
        return None
    if isinstance(value, np.ndarray):
        try:
            parts = [float(x) for x in re.split(r"[,\s]+", raw.strip("[]()")) if x]
            if len(parts) == value.size:
                return np.array(parts, dtype=value.dtype).reshape(value.shape)
        except Exception:
            return None
    return None


def _enum_members(value: Any) -> Dict[str, Any]:
    cls = type(value)
    members = getattr(cls, "__members__", None)
    if not members:
        return {}
    out, seen = {}, set()
    for name, member in members.items():
        try:
            key = int(member)
        except Exception:
            key = member
        if key in seen or name.isupper():
            continue
        seen.add(key)
        out[name] = member
    return out


def _is_enum(value: Any) -> bool:
    return hasattr(value, "name") and hasattr(value, "value") and bool(getattr(type(value), "__members__", None))


def _is_ovito_object(value: Any) -> bool:
    return hasattr(value, "object_title") and value.__class__.__module__.startswith("ovito")


def _class_default(obj: Any, name: str) -> Any:
    """Fall back to instantiating a fresh object to obtain the default value."""
    try:
        fresh = type(obj)()
        return getattr(fresh, name)
    except Exception:
        return None


def describe_object(obj: Any, depth: int = 0, context: Optional[dict] = None) -> List[Param]:
    """Return the public, user-facing parameters of *obj*, in declaration order.

    ``depth`` limits recursion into nested visual-element objects.
    ``context`` may carry ``properties`` (list of available data property names)
    so string parameters that reference a property can be offered as a combo box.
    """
    params: List[Param] = []
    try:
        names = [n for n in dir(obj) if not n.startswith("_") and n not in _BASE_ATTRS]
    except Exception:
        return params

    for name in names:
        try:
            value = getattr(obj, name)
        except Exception:
            continue
        if isinstance(value, type):          # nested enum class itself, not a value
            continue
        if callable(value):                  # helper methods are not parameters
            continue

        doc = _doc_of(type(obj), name)
        raw = _raw_default(doc)
        default = _coerce_default(raw, value)
        if default is None and raw is None:
            fallback = _class_default(obj, name)
            if not isinstance(fallback, (np.ndarray, type(None))) or isinstance(fallback, np.ndarray):
                default = fallback

        # bool must be checked before int (bool subclasses int)
        if isinstance(value, (bool, np.bool_)):
            kind = "bool"
        elif _is_enum(value):
            kind = "enum"
        elif isinstance(value, (int, np.integer)):
            kind = "int"
        elif isinstance(value, (float, np.floating)):
            kind = "float"
        elif isinstance(value, str):
            kind = "str"
        elif isinstance(value, np.ndarray):
            if value.shape == (3,) and value.dtype.kind == "f":
                kind = "vec3"
            elif value.shape == (3,) and value.dtype.kind in "iu":
                kind = "vec3i"
            else:
                kind = "readonly"
        elif isinstance(value, (tuple, list)) and len(value) == 3 and all(isinstance(x, (int, np.integer)) for x in value):
            kind = "vec3i"
        elif isinstance(value, (set, frozenset, list, tuple, dict)):
            kind = "collection"
        elif value is None:
            kind = "readonly"
        elif _is_ovito_object(value) and depth < 2:
            kind = "object"
        else:
            kind = "readonly"

        p = Param(name=name, kind=kind, value=value, default=default, doc=doc,
                  summary=_summary_of(doc), obj=obj)
        if kind == "enum":
            p.enum_members = _enum_members(value)
        if kind == "object":
            p.children = describe_object(value, depth + 1, context)
            if not p.children:
                p.kind = "readonly"
        params.append(p)
    return params


def apply_value(param: Param, value: Any) -> None:
    """Write a new value back to the owning OVITO object and notify it."""
    setattr(param.obj, param.name, value)
    try:
        param.obj.notify_object_changed()
    except Exception:
        pass


def modifier_display_name(mod: Any) -> str:
    try:
        return mod.object_title or type(mod).__name__
    except Exception:
        return type(mod).__name__
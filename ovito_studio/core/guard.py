"""Global guard that pauses viewport rendering while the scene is being mutated.

OVITO's importer and renderer both spin the Qt event loop internally.  Without this
gate, a viewport timer can fire during ``import_file()`` and render a half-built
scene, which crashes the native renderer.  Mutating Session methods are wrapped with
``rendering_guard``; canvases simply requeue while the counter is non-zero.
"""
from __future__ import annotations

import contextlib
import functools

_depth = 0


def is_busy() -> bool:
    return _depth > 0


@contextlib.contextmanager
def busy():
    global _depth
    _depth += 1
    try:
        yield
    finally:
        _depth = max(0, _depth - 1)


def rendering_guard(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with busy():
            return fn(*args, **kwargs)
    return wrapper
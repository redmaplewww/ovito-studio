"""OVITO Studio — a desktop shell for the free, MIT-licensed OVITO Python module.

The GUI layout follows the familiar OVITO command-panel workflow, but this package
contains no OVITO Pro code and does not touch any license mechanism: every analysis,
renderer and file format is invoked through the public ``ovito`` Python API.
"""

# Workaround for a stray top-level ``typing.py`` that some legacy packages drop into
# site-packages.  Preloading the stdlib module makes the OVITO plugin loader resolve
# ``typing`` correctly.  Harmless on a clean interpreter.
import typing  # noqa: F401,E402
import importlib.abc  # noqa: F401,E402

__version__ = "1.0.0"
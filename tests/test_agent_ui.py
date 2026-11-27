"""Pytest wrapper for the deterministic (non-LLM) Agent UI/test scripts.

The project's regression checks are standalone scripts.  Running them in
separate processes keeps OVITO/Qt state isolated between cases.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = [
    "agent_recipes.py",
    "agent_host_tools.py",
    "agent_dialog_smoke.py",
    "agent_ui_theme.py",
]


@pytest.mark.parametrize("script", SCRIPTS)
def test_agent_script(script: str) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    completed = subprocess.run(
        [sys.executable, str(ROOT / "tests" / script)],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=300,
    )
    assert completed.returncode == 0, (
        f"{script} failed with {completed.returncode}\n"
        f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
    )
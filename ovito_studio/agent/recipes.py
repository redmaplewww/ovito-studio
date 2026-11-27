"""User-approved, JSON-only operation recipes (never executable Python)."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Iterable

RECIPE_VERSION = 1
_ALLOWED_TOOLS = {
    "add_modifier", "set_modifier_parameter", "toggle_modifier", "move_modifier",
    "set_frame", "set_view", "fit_view",
}
_MAX_STEPS = 50
_MAX_JSON_BYTES = 128 * 1024


class RecipeError(ValueError):
    """Invalid or unsafe recipe data."""


def recipe_dir() -> Path:
    """Return the per-user recipe directory without creating it."""
    root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(root) / "OVITO Studio" / "recipes"


def _json_value(value: Any, depth: int = 0) -> Any:
    if depth > 12:
        raise RecipeError("Recipe parameters are nested too deeply")
    if value is None or isinstance(value, (str, bool, int)):
        if isinstance(value, str) and len(value) > 4096:
            raise RecipeError("Recipe string parameter is too long")
        return value
    if isinstance(value, float):
        if not (float("-inf") < value < float("inf")):
            raise RecipeError("Recipe contains a non-finite number")
        return value
    if isinstance(value, list):
        if len(value) > 256:
            raise RecipeError("Recipe array is too large")
        return [_json_value(item, depth + 1) for item in value]
    if isinstance(value, dict):
        if len(value) > 128 or any(not isinstance(key, str) or len(key) > 128 for key in value):
            raise RecipeError("Recipe object is too large")
        return {key: _json_value(item, depth + 1) for key, item in value.items()}
    raise RecipeError(f"Unsupported recipe value: {type(value).__name__}")


def validate_recipe(document: Any) -> dict:
    if not isinstance(document, dict) or document.get("version") != RECIPE_VERSION:
        raise RecipeError("Unsupported recipe format")
    name = document.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        raise RecipeError("Recipe name is required (max 120 characters)")
    steps = document.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= _MAX_STEPS:
        raise RecipeError(f"Recipe must contain 1–{_MAX_STEPS} steps")
    clean_steps = []
    for index, step in enumerate(steps):
        if not isinstance(step, dict) or set(step) - {"tool", "arguments"}:
            raise RecipeError(f"Invalid recipe step {index + 1}")
        tool = step.get("tool")
        args = step.get("arguments", {})
        if tool not in _ALLOWED_TOOLS:
            raise RecipeError(f"Tool is not allowed in recipes: {tool!r}")
        if not isinstance(args, dict):
            raise RecipeError(f"Recipe step {index + 1} arguments must be an object")
        clean_steps.append({"tool": tool, "arguments": _json_value(args)})
    result = {"version": RECIPE_VERSION, "name": name.strip(), "steps": clean_steps}
    if len(json.dumps(result, ensure_ascii=False).encode("utf-8")) > _MAX_JSON_BYTES:
        raise RecipeError("Recipe is larger than 128 KiB")
    return result


def save_recipe(name: str, steps: Iterable[dict], directory: Path | None = None) -> Path:
    safe_name = name.strip()
    if not safe_name or len(safe_name) > 120:
        raise RecipeError("Recipe name is required (max 120 characters)")
    stem = re.sub(r"[^a-zA-Z0-9._-]+", "-", safe_name).strip(".-_")[:64] or "recipe"
    document = validate_recipe({"version": RECIPE_VERSION, "name": safe_name, "steps": list(steps)})
    target_dir = Path(directory) if directory else recipe_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{stem}.ovrecipe.json"
    # Never overwrite another recipe silently.
    if target.exists():
        suffix = 2
        while (target_dir / f"{stem}-{suffix}.ovrecipe.json").exists():
            suffix += 1
        target = target_dir / f"{stem}-{suffix}.ovrecipe.json"
    payload = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    fd, temporary = tempfile.mkstemp(prefix=".recipe-", suffix=".tmp", dir=target_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return target


def load_recipe(path: str | os.PathLike[str]) -> dict:
    target = Path(path)
    if target.suffix.lower() != ".json" or not target.name.endswith(".ovrecipe.json"):
        raise RecipeError("Only .ovrecipe.json files are accepted")
    raw = target.read_bytes()
    if len(raw) > _MAX_JSON_BYTES:
        raise RecipeError("Recipe is larger than 128 KiB")
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RecipeError(f"Cannot read recipe JSON: {exc}") from exc
    return validate_recipe(document)


def list_recipes(directory: Path | None = None) -> list[Path]:
    target_dir = Path(directory) if directory else recipe_dir()
    if not target_dir.is_dir():
        return []
    return sorted((path for path in target_dir.glob("*.ovrecipe.json") if path.is_file()),
                  key=lambda path: path.name.casefold())

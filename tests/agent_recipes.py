"""Recipe format: JSON-only, allowlisted tools, safe paths."""
import json
import sys
import tempfile
from pathlib import Path

from ovito_studio.agent.recipes import (
    RecipeError, list_recipes, load_recipe, save_recipe, validate_recipe,
)


def expect_error(document, label):
    try:
        validate_recipe(document)
    except RecipeError:
        return
    raise AssertionError(f"expected rejection: {label}")


def main() -> int:
    base = {"version": 1, "name": "demo", "steps": [{"tool": "set_frame", "arguments": {"frame": 3}}]}
    assert validate_recipe(base)["steps"][0]["tool"] == "set_frame"

    expect_error({"version": 99, "name": "x", "steps": base["steps"]}, "wrong version")
    expect_error({"version": 1, "name": "", "steps": base["steps"]}, "empty name")
    expect_error({"version": 1, "name": "x", "steps": []}, "no steps")
    expect_error({"version": 1, "name": "x", "steps": [{"tool": "run_python", "arguments": {}}]}, "unknown tool")
    expect_error({"version": 1, "name": "x", "steps": [{"tool": "set_frame", "arguments": {"frame": 1}, "code": "x"}]}, "extra key")
    expect_error({"version": 1, "name": "x", "steps": [{"tool": "set_frame", "arguments": {"frame": float("inf")}}]}, "non-finite")
    expect_error({"version": 1, "name": "x", "steps": [{"tool": "set_frame", "arguments": "frame"}]}, "non-object args")

    with tempfile.TemporaryDirectory() as tmp:
        first = save_recipe("我的 常用/操作", [{"tool": "fit_view", "arguments": {}}], Path(tmp))
        second = save_recipe("我的 常用/操作", [{"tool": "fit_view", "arguments": {}}], Path(tmp))
        assert first != second, "must not overwrite an existing recipe"
        assert first.name.endswith(".ovrecipe.json")
        loaded = load_recipe(first)
        assert loaded["name"] == "我的 常用/操作" and loaded["steps"][0]["tool"] == "fit_view"
        assert len(list_recipes(Path(tmp))) == 2

        bad = Path(tmp) / "evil.json"
        bad.write_text(json.dumps(base), encoding="utf-8")
        try:
            load_recipe(bad)
        except RecipeError:
            pass
        else:
            raise AssertionError("non-.ovrecipe.json files must be rejected")

        outside = Path(tmp) / "not-a-recipe.txt"
        outside.write_text("{}", encoding="utf-8")
        try:
            load_recipe(outside)
        except RecipeError:
            pass
        else:
            raise AssertionError("non-recipe extensions must be rejected")

    print("PASS: recipe validation, no-overwrite save, load and listing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
"""Validate declared parity evidence. Test assertions and capture provenance need review."""
from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path


def local_path(root: Path, value: str) -> Path:
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise ValueError(f"expected a relative path: {value!r}")
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"path outside project: {value}")
    return path


def check_evidence(root: Path) -> tuple[list[str], list[dict], dict]:
    try:
        config = tomllib.loads((root / "eir.toml").read_text(encoding="utf-8"))
        units = config.get("units", [])
        if not isinstance(units, list) or not units:
            raise ValueError("declare at least one [[units]] entry")
        seen = set()
        for unit in units:
            for key in ("test", "fixture", "cargo_root"):
                if not isinstance(unit.get(key), str) or not unit[key].strip():
                    raise ValueError(f"unit missing {key}")
            key = (unit["cargo_root"], unit["test"])
            if key in seen:
                raise ValueError(f"duplicate parity test: {key}")
            seen.add(key)
            fixture = local_path(root, unit["fixture"])
            if not fixture.is_file() or not any(
                a == "tests" and b == "fixtures"
                for a, b in zip(fixture.relative_to(root).parts, fixture.relative_to(root).parts[1:])
            ) or fixture.name == "ORACLE.sha256":
                raise ValueError(f"invalid fixture: {unit['fixture']}")
            local_path(root, unit["cargo_root"])
        ui = config.get("ui", {})
        if type(ui.get("enabled")) is not bool:
            raise ValueError("set [ui] enabled to true or false")
        if ui["enabled"]:
            for key in ("original", "port"):
                if not isinstance(ui.get(key), str) or not local_path(root, ui[key]).is_dir():
                    raise ValueError(f"missing UI directory: {key}")
            if local_path(root, ui["original"]) == local_path(root, ui["port"]):
                raise ValueError("original and port UI directories must differ")
            states = ui.get("states")
            if not isinstance(states, list) or not states or any(
                not isinstance(s, str) or Path(s).name != s or not s.endswith(".png")
                for s in states
            ) or len(set(states)) != len(states):
                raise ValueError("declare unique PNG filenames in ui.states")
        return [], units, ui
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        return [f"eir.toml: {exc}"], [], {}


def check_visual(root: Path, ui: dict) -> list[str]:
    if not ui["enabled"]:
        return []
    original = local_path(root, ui["original"])
    port = local_path(root, ui["port"])
    expected = set(ui["states"])
    for folder in (original, port):
        actual = {p.name for p in folder.glob("*.png") if p.is_file()}
        if actual != expected:
            return [f"UI captures in {folder}: missing {sorted(expected - actual)}, extra {sorted(actual - expected)}"]
    import tempfile
    with tempfile.TemporaryDirectory(prefix="eir-diff-") as out:
        cmd = [sys.executable, str(Path(__file__).with_name("visual_diff.py")),
               str(original), str(port), "--out", out]
        result = subprocess.run(cmd, check=False)
    return [] if result.returncode == 0 else ["UI comparison failed (Pillow required)"]


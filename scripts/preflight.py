#!/usr/bin/env python3
"""Detect the original's stack, check tools and list the references to read.

  preflight.py <original-dir>
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

SKIP = {".git", "node_modules", "target", "dist", "build", "out", "vendor", "venv", ".venv", "__pycache__"}
GAME_JS = {"three", "phaser", "pixi.js", "babylonjs", "@babylonjs/core", "kaboom", "kaplay", "matter-js"}


def binary_kind(path: Path) -> str:
    """Best-effort guess from headers and markers: native, .NET, Go, PyInstaller."""
    data = path.read_bytes()
    if data[:2] == b"MZ" and len(data) > 0x40:
        pe = int.from_bytes(data[0x3C:0x40], "little")
        if data[pe:pe + 4] == b"PE\0\0":
            optional = pe + 24
            magic = int.from_bytes(data[optional:optional + 2], "little")
            directories = optional + (112 if magic == 0x20B else 96)
            count = int.from_bytes(data[directories - 4:directories], "little")
            clr = directories + 14 * 8  # CLR runtime header
            if count > 14 and int.from_bytes(data[clr:clr + 4], "little"):
                return ".NET binary"
    if b"MEI\x0c\x0b\x0a\x0b\x0e" in data:
        return "PyInstaller binary"
    if b"Go build ID:" in data:
        return "Go binary"
    return "native binary"


def detect(root: Path) -> tuple[set[str], set[str]]:
    stacks: set[str] = set()
    refs = {"parity-oracle.md", "validation.md", "stack-map.md", "rust-anti-patterns.md"}
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for name in files:
            path, ext = Path(base, name), Path(name).suffix.lower()
            if name == "package.json":
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                except (ValueError, TypeError, AttributeError):
                    continue
                if "electron" in deps:
                    stacks.add("electron")
                if GAME_JS & deps.keys():
                    stacks.add("web game")
            elif ext in (".html", ".js", ".ts", ".tsx", ".jsx"):
                stacks.add("web/js")
                if ext != ".tsx" and path.stat().st_size < 5_000_000:
                    text = path.read_text(encoding="utf-8", errors="replace")
                    if "requestAnimationFrame" in text and ("getContext(" in text or "THREE." in text):
                        stacks.add("web game")
            elif ext == ".py":
                stacks.add("python")
                if "import pygame" in path.read_text(encoding="utf-8", errors="replace"):
                    stacks.add("python game")
            elif ext in (".c", ".cpp", ".cc", ".h", ".hpp"):
                stacks.add("c/c++")
                if "#include <SDL" in path.read_text(encoding="utf-8", errors="replace"):
                    stacks.add("sdl game")
            elif ext == ".lua":
                stacks.add("lua")
            elif name == "project.godot":
                stacks.add("godot game")
            elif ext == ".unity":
                stacks.add("unity game")
            elif ext == ".asar":
                stacks.add("app.asar")
            elif ext in (".exe", ".dll", ".so", ".dylib"):
                # Libraries next to the program do not decide the route; executables do.
                stacks.add(binary_kind(path) if ext == ".exe" else "library")
            elif ext == ".jar":
                stacks.add("java")
    if any(s.endswith("game") for s in stacks):
        refs |= {"games.md", "performance.md", "ui-parity-check.md"}
    if stacks & {"electron", "app.asar"}:
        refs |= {"electron-to-tauri.md", "ui-parity-check.md"}
    if "web/js" in stacks:
        refs.add("ui-parity-check.md")
    if stacks & {"python", "c/c++"}:
        refs.add("cpp-python-to-rust.md")
    compiled = any(s.endswith("binary") for s in stacks) or bool(stacks & {"library", "java"})
    if compiled and not stacks & {"electron", "app.asar", "web/js", "python", "c/c++"}:
        refs |= {"binary-to-rust.md", "ui-parity-check.md"}
    return stacks, refs


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        print(__doc__)
        return 2
    stacks, refs = detect(Path(sys.argv[1]))
    print("stack:", ", ".join(sorted(stacks)) or "unknown (inspect by hand)")
    print("read:", ", ".join(f"references/{r}" for r in sorted(refs)))
    missing = [t for t in ("cargo", "git") if not shutil.which(t)]
    if shutil.which("cargo") and not shutil.which("cargo-clippy"):
        missing.append("clippy")
    print("missing tools:", ", ".join(missing) or "none")
    if Path("PORT_PLAN.md").is_file():
        print("PORT_PLAN.md found: resume the port, do not restart it")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())

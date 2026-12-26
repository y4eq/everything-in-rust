#!/usr/bin/env python3
"""Print source files in Leaf -> Root order from static imports (JS/TS, Python, C/C++).

  leaf_order.py <source-dir>

Heuristic: dynamic imports, IPC channels and path aliases are not seen.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

SKIP = {".git", "node_modules", "target", "dist", "build", "out", "vendor", "venv", ".venv", "__pycache__"}
JS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte")
PY = (".py",)
C = (".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx")

JS_IMPORT = re.compile(r"""(?:\bfrom\s*|\brequire\(\s*|\bimport\(\s*|\bimport\s+)['"](\.[^'"]*)['"]""")
C_INCLUDE = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.M)
PY_IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+([.\w]+)[ \t]+import[ \t]+(\([^)]*\)|[^\n#]+)|import[ \t]+([\w., \t]+))", re.M)


def collect(root: Path) -> set[Path]:
    found = set()
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP]
        found |= {Path(base, f).resolve() for f in files
                  if f.endswith(JS + PY + C) and not f.endswith(".min.js")}
    return found


def first(candidates, files: set[Path]) -> set[Path]:
    for c in candidates:
        if (r := Path(os.path.normpath(c))) in files:
            return {r}
    return set()


def dependencies(path: Path, root: Path, files: set[Path]) -> set[Path]:
    text = path.read_text(encoding="utf-8", errors="replace")
    deps: set[Path] = set()
    if path.suffix in JS:
        for spec in JS_IMPORT.findall(text):
            base = path.parent / spec
            stem = base.with_suffix("") if base.suffix in (".js", ".jsx") else base
            deps |= first([base, *(Path(f"{stem}{e}") for e in JS),
                           *(base / f"index{e}" for e in JS)], files)
    elif path.suffix in C:
        for spec in C_INCLUDE.findall(text):
            hit = first([path.parent / spec, root / spec, root / "include" / spec, root / "src" / spec], files)
            deps |= hit or {f for f in files if f.as_posix().endswith("/" + spec)}
    else:
        def module(name: str, base: Path) -> set[Path]:
            p = base.joinpath(*name.split(".")) if name else base
            return first([Path(f"{p}.py"), p / "__init__.py"], files)

        bases = [path.parent, root, root / "src"]
        for source, names, plain in PY_IMPORT.findall(text):
            if plain:
                for name in plain.split(","):
                    words = name.split()
                    if words:
                        deps |= next((h for b in bases if (h := module(words[0], b))), set())
                continue
            dots = len(source) - len(source.lstrip("."))
            package = source[dots:]
            search = [path.parents[dots - 1]] if dots else bases
            for base in search:
                subs = set()
                for name in re.findall(r"(\w+)(?:\s+as\s+\w+)?", names):
                    subs |= module(f"{package}.{name}" if package else name, base)
                hit = subs or module(package, base)
                if hit:
                    deps |= hit
                    break
    return deps - {path}


def components(graph: dict[Path, set[Path]]) -> list[list[Path]]:
    """Tarjan, iterative. Components come out dependencies-first."""
    index: dict[Path, int] = {}
    low: dict[Path, int] = {}
    stack, on_stack, out = [], set(), []
    for start in sorted(graph):
        if start in index:
            continue
        work = [(start, iter(sorted(graph[start])))]
        index[start] = low[start] = len(index)
        stack.append(start)
        on_stack.add(start)
        while work:
            node, children = work[-1]
            child = next(children, None)
            if child is None:
                work.pop()
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[node])
                if low[node] == index[node]:
                    group = []
                    while True:
                        member = stack.pop()
                        on_stack.discard(member)
                        group.append(member)
                        if member == node:
                            break
                    out.append(sorted(group))
            elif child not in index:
                index[child] = low[child] = len(index)
                stack.append(child)
                on_stack.add(child)
                work.append((child, iter(sorted(graph[child]))))
            elif child in on_stack:
                low[node] = min(low[node], index[child])
    return out


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).resolve()
    files = collect(root)
    if not files:
        print("no JS/TS, Python or C/C++ files found")
        return 1
    graph = {f: dependencies(f, root, files) for f in files}
    for step, group in enumerate(components(graph), 1):
        names = ", ".join(f.relative_to(root).as_posix() for f in group)
        needs = sorted({d.relative_to(root).as_posix() for f in group for d in graph[f] if d not in group})
        tag = "CYCLE " if len(group) > 1 else ""
        print(f"{step:4}. {tag}{names}" + (f"   <- {', '.join(needs)}" if needs else "   (leaf)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

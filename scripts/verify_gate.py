#!/usr/bin/env python3
"""EIR final gate. Python 3.11+, standard library only.

  verify_gate.py --root .            full gate
  verify_gate.py --lock-oracle       hash new fixtures (never re-hashes changed ones)
  verify_gate.py --skip-cargo        quick static scan; never reports a pass
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from eir_evidence import check_evidence, check_visual

SKIP_DIRS = {".git", "target", "node_modules", "original", "dist", ".venv", "venv",
             ".agents", ".claude", ".opencode"}
TEST_DIRS = {"tests", "benches", "examples"}
LOCK_NAME = "ORACLE.sha256"

STUB = re.compile(r"\b(?:todo|unimplemented)!\s*[(\[{]")
TODO_COMMENT = re.compile(r"\b(?:TODO|FIXME)\b")
UNWRAP = re.compile(r"(?:\.\s*|::)unwrap(?:_err)?(?:_unchecked)?\b")
EXPECT = re.compile(r"\.\s*expect(?:_err)?\s*\(")
ALLOW = re.compile(r"#!?\[\s*(?:cfg_attr\s*\([^\]]*?)?(?:allow|expect)\s*\(([^)]*)\)")
BANNED_ALLOW = re.compile(
    r"clippy::(?:unwrap_used|todo|unimplemented|all|restriction)\b|(?<![:\w])warnings\b")
IGNORE = re.compile(r"#\[\s*ignore\b|#\[\s*cfg_attr\s*\([^\]]*\bignore\b")
# `not(test)` is production code, so attributes containing `not` are never treated as test-only.
TEST_ATTR = re.compile(
    r"(?![^\]]*\bnot\s*\()"
    r"#\[\s*(?:(?:\w+\s*::\s*)*test\b[^\]]*|cfg\s*\(\s*(?:all\s*\([^\]]*?\btest\b[^\]]*|test\s*\)))\]")

# Comments, strings and char literals. Lifetimes ('a) do not match the char branch.
TOKEN = re.compile(
    r"""(?P<line>//[^\n]*)
      | (?P<block>/\*)
      | (?P<raw>(?<![\w])[bc]?r(?P<h>\#*)".*?"(?P=h))
      | (?P<str>(?:(?<![\w])[bc])?"(?:\\.|[^"\\])*")
      | (?P<char>'(?:\\(?:u\{[0-9a-fA-F_]+\}|x[0-9a-fA-F]{2}|.)|[^\\'\n])')
    """, re.X | re.S)


def blank(text: str) -> str:
    return re.sub(r"[^\n]", " ", text)


def split_source(src: str) -> tuple[str, str]:
    """Return (code without comments/literals, comments only); line numbers are kept."""
    code, comments, pos = [], [], 0
    while True:
        m = TOKEN.search(src, pos)
        if not m:
            break
        start, end = m.start(), m.end()
        if m.lastgroup == "block":  # Rust block comments nest
            depth = 1
            for d in re.finditer(r"/\*|\*/", src[end:]):
                depth += 1 if d.group() == "/*" else -1
                if depth == 0:
                    end += d.end()
                    break
            else:
                end = len(src)
        plain, chunk = src[pos:start], src[start:end]
        is_comment = m.lastgroup in ("line", "block")
        code += [plain, blank(chunk)]
        comments += [blank(plain), chunk if is_comment else blank(chunk)]
        pos = end
    code.append(src[pos:])
    comments.append(blank(src[pos:]))
    return "".join(code), "".join(comments)


# Items that end at `}` or `;`: a comma in `Result<(), E>` or `<A, B>` does not end them.
ITEM_HEAD = re.compile(
    r"(?:\s|#\[[^\]]*\])*(?:pub(?:\s*\([^)]*\))?\s+)?(?:(?:async|unsafe|const|extern)\s+)*"
    r"(?:fn|mod|impl|struct|enum|trait|use|static|const|type)\b")


def item_end(code: str, start: int) -> int:
    """End of the item that starts after an attribute: its `;` or matching `}`."""
    depth = 0
    ends = ";" if ITEM_HEAD.match(code, start) else ";,"
    for i in range(start, len(code)):
        c = code[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth < 0:  # attribute on the last field or arm
                return i
            if depth == 0 and c == "}":
                return i + 1
        elif c in ends and depth == 0:
            return i + 1
    return len(code)


def strip_tests(code: str) -> tuple[str, list[str]]:
    """Blank test-only items. Also return names of `#[cfg(test)] mod x;` files."""
    if re.search(r"#!\[\s*cfg\s*\(\s*test\s*\)\s*\]", code):
        return blank(code), []
    test_mods: list[str] = []
    while m := TEST_ATTR.search(code):
        end = item_end(code, m.end())
        item = code[m.start():end]
        if decl := re.search(r"\bmod\s+(\w+)\s*;\s*$", item):
            test_mods.append(decl.group(1))
        code = code[:m.start()] + blank(item) + code[end:]
    return code, test_mods


def walk(root: Path, suffix: str):
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if name.endswith(suffix):
                yield Path(base) / name


def scan_sources(root: Path) -> tuple[list[str], list[str]]:
    problems: list[str] = []
    allowed_expects: list[str] = []
    files = list(walk(root, ".rs"))
    if not files:
        return [f"no .rs files under {root}: wrong --root?"], []

    parsed = {}
    test_files: set[Path] = set()
    for path in files:
        raw = path.read_text(encoding="utf-8", errors="replace")
        code, comments = split_source(raw)
        prod, test_mods = strip_tests(code)
        parsed[path] = (raw, code, comments, prod)
        base = path.parent if path.name in ("lib.rs", "main.rs", "mod.rs") else path.with_suffix("")
        for mod in test_mods:
            test_files |= {base / f"{mod}.rs", base / mod / "mod.rs"}

    for path, (raw, code, comments, prod) in parsed.items():
        rel = path.relative_to(root)
        lines = raw.splitlines()
        is_test = path in test_files or bool(TEST_DIRS & set(rel.parts[:-1]))

        def report(text: str, match: re.Match, what: str) -> int:
            number = text.count("\n", 0, match.start()) + 1
            problems.append(f"{rel}:{number}: {what}: {lines[number - 1].strip()[:90]}")
            return number

        for m in STUB.finditer(code):
            report(code, m, "stub")
        for m in TODO_COMMENT.finditer(comments):
            report(comments, m, "TODO comment")
        for m in IGNORE.finditer(code):
            report(code, m, "ignored test")
        for m in ALLOW.finditer(code):
            if BANNED_ALLOW.search(m.group(1)):
                report(code, m, "forbidden lint allow")
        if is_test:
            continue
        for m in UNWRAP.finditer(prod):
            report(prod, m, "unwrap in production code")
        for m in EXPECT.finditer(prod):
            number = prod.count("\n", 0, m.start()) + 1
            above = "\n".join(lines[max(0, number - 6):number])
            if "clippy::expect_used" in above and "INVARIANT:" in above:
                allowed_expects.append(f"{rel}:{number}")
            else:
                report(prod, m, "expect without allow + INVARIANT comment")
    return problems, allowed_expects


def fixture_files(root: Path):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        parts = Path(base).relative_to(root).parts
        if any(parts[i:i + 2] == ("tests", "fixtures") for i in range(len(parts))):
            yield from (Path(base) / f for f in files if f != LOCK_NAME)


def current_hashes(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(fixture_files(root))}


def read_lock(root: Path) -> dict[str, str]:
    lock = root / LOCK_NAME
    if not lock.is_file():
        return {}
    pairs = (line.split("  ", 1) for line in lock.read_text(encoding="utf-8").splitlines() if line)
    return {name: digest for digest, name in pairs}


def check_oracle(root: Path, lock_new: bool) -> list[str]:
    now, locked = current_hashes(root), read_lock(root)
    if not now and not locked:
        return ["no files in tests/fixtures/: there is no oracle"]
    problems = [f"oracle removed: {n}" for n in locked if n not in now]
    problems += [f"oracle changed after lock: {n}" for n in locked if n in now and now[n] != locked[n]]
    added = [n for n in now if n not in locked]
    if lock_new and not problems:
        merged = {**locked, **{n: now[n] for n in added}}
        (root / LOCK_NAME).write_text(
            "".join(f"{merged[n]}  {n}\n" for n in sorted(merged)), encoding="utf-8")
        print(f"[OK] locked {len(added)} new fixture(s); commit {LOCK_NAME}")
    elif not lock_new:
        problems += [f"fixture not locked (run --lock-oracle): {n}" for n in added]
    return problems


def check_plan(root: Path) -> list[str]:
    plan = root / "PORT_PLAN.md"
    if not plan.is_file():
        return ["PORT_PLAN.md not found"]
    text = plan.read_text(encoding="utf-8", errors="replace")
    blocks = re.findall(r"<!-- gate:must-be-checked -->(.*?)<!-- /gate -->", text, re.S)
    if not blocks:
        return ["PORT_PLAN.md has no gate blocks (use templates/PORT_PLAN.md)"]
    items = [ln.strip() for b in blocks for ln in b.splitlines() if re.match(r"\s*[-*] \[", ln)]
    if not items:
        return ["PORT_PLAN.md gate blocks have no items"]
    return [f"pending in PORT_PLAN.md: {ln[:90]}" for ln in items
            if not re.match(r"[-*] \[[xX]\]", ln)]


def cargo_roots(root: Path) -> tuple[list[Path], list[str]]:
    """Directories to run cargo in: workspaces and standalone packages."""
    manifests, problems = {}, []
    for path in walk(root, "Cargo.toml"):
        if path.name != "Cargo.toml" or TEST_DIRS & set(path.relative_to(root).parts):
            continue
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as e:
            problems.append(f"{path.relative_to(root)}: {e}")
            continue
        manifests[path.parent] = data
        tables = [data, data.get("workspace", {}), *data.get("target", {}).values()]
        for table in tables:
            for key in ("dependencies", "dev-dependencies", "build-dependencies"):
                for name, spec in table.get(key, {}).items():
                    version = spec.get("version") if isinstance(spec, dict) else spec
                    if version == "*":
                        problems.append(f"{path.relative_to(root)}: wildcard version for {name}")
    workspaces = [d for d, m in manifests.items() if "workspace" in m]
    roots = [d for d in manifests
             if d in workspaces or not any(w in d.parents for w in workspaces)]
    if not roots:
        problems.append("no Cargo.toml found")
    return sorted(roots), problems


def run_cargo(directory: Path, args: list[str]) -> tuple[bool, str]:
    print(f"[RUN] ({directory}) cargo {' '.join(args)}", flush=True)
    env = {**os.environ, "INSTA_UPDATE": "no"}  # snapshots are never auto-accepted
    proc = subprocess.Popen(["cargo", *args], cwd=directory, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding="utf-8", errors="replace")
    output = []
    for line in proc.stdout:
        print(line, end="")
        output.append(line)
    return proc.wait() == 0, "".join(output)


def has_library(directory: Path) -> bool:
    """`cargo --lib` is an error when no package has a library target."""
    return any(
        (m.parent / "src" / "lib.rs").is_file()
        or "lib" in tomllib.loads(m.read_text(encoding="utf-8"))
        for m in walk(directory, "Cargo.toml") if m.name == "Cargo.toml")


def check_cargo(roots: list[Path], target: str | None) -> list[str]:
    if not shutil.which("cargo"):
        return ["cargo not found in PATH"]
    extra = ["--target", target] if target else []
    problems, passed = [], 0
    for directory in roots:
        targets = ["--lib", "--bins"] if has_library(directory) else ["--bins"]
        steps = [
            ["clippy", "--workspace", "--all-targets", *extra, "--", "-D", "warnings"],
            # --lib --bins: test code is not compiled, so only production is linted.
            ["clippy", "--workspace", *targets, *extra, "--",
             "-D", "clippy::unwrap_used", "-D", "clippy::expect_used",
             "-D", "clippy::todo", "-D", "clippy::unimplemented", "-D", "clippy::dbg_macro"],
            ["test", "--workspace", *extra],
        ]
        for args in steps:
            ok, output = run_cargo(directory, args)
            if not ok:
                problems.append(f"cargo {args[0]} failed in {directory}")
            if args[0] == "test":
                results = re.findall(r"test result: \w+\. (\d+) passed; \d+ failed; (\d+) ignored", output)
                passed += sum(int(p) for p, _ in results)
                if any(int(i) for _, i in results):
                    problems.append(f"ignored tests (including doctests) in {directory}")
    if not problems and passed == 0:
        problems.append("cargo test ran zero tests")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="EIR final gate")
    parser.add_argument("--root", default=".", type=Path)
    parser.add_argument("--lock-oracle", action="store_true")
    parser.add_argument("--skip-cargo", action="store_true")
    parser.add_argument("--target", help="target triple for clippy, e.g. x86_64-pc-windows-msvc")
    args = parser.parse_args()
    root = args.root.resolve()

    if args.lock_oracle:
        problems = check_oracle(root, lock_new=True)
    else:
        problems, expects = scan_sources(root)
        problems += check_oracle(root, lock_new=False)
        problems += check_plan(root)
        roots, manifest_problems = cargo_roots(root)
        problems += manifest_problems
        if expects:
            print(f"[INFO] justified expect() to review: {', '.join(expects)}")
        evidence_problems, units, ui = check_evidence(root)
        problems += evidence_problems
        for unit in units:
            if (root / unit["cargo_root"]).resolve() not in roots:
                problems.append(f"unknown Cargo root: {unit['cargo_root']}")
        if not args.skip_cargo and roots:
            problems += check_cargo(roots, args.target)
            if not evidence_problems:
                for unit in units:
                    directory = (root / unit["cargo_root"]).resolve()
                    if directory not in roots:
                        continue
                    extra = ["--target", args.target] if args.target else []
                    ok, output = run_cargo(directory, ["test", "--workspace", *extra, unit["test"], "--", "--exact"])
                    counts = re.findall(r"test result: \w+\. (\d+) passed; (\d+) failed; (\d+) ignored", output)
                    if not ok or sum(int(p) for p, _, _ in counts) != 1 or any(int(i) for _, _, i in counts):
                        problems.append(f"parity test must run exactly once and pass: {unit['test']}")
                problems += check_visual(root, ui)

    if problems:
        print(f"\n[FAIL] {len(problems)} problem(s):")
        for problem in problems:
            print("  -", problem)
        return 1
    if args.skip_cargo and not args.lock_oracle:
        print("[PARTIAL] static checks are clean; clippy and tests did NOT run")
        return 2
    print("[PASS] EIR gate" if not args.lock_oracle else "[OK] oracle lock")
    return 0


if __name__ == "__main__":
    sys.exit(main())

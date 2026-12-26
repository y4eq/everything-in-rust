---
name: everything-in-rust
description: Rewrite, port or remake existing games and programs as native Rust with verified behavioral, visual and feel parity (Electron, web/canvas games, JS/TS, Python/pygame, C/C++/SDL, Godot, compiled binaries). Use whenever the user asks to port, rewrite, remake, recreate, migrate, convert or "make it in Rust", including one module, Electron to Tauri, a game remake, or making an app lighter or faster by replacing its runtime, even if the word "parity" never appears.
license: MIT
metadata:
  author: y4eq
  version: "3.1.0"
---

# Everything in Rust (EIR): parity-driven porting

The running original is the specification. Read it and run it; never rewrite from memory, a README or "how such apps usually work".

## Hard stops
1. **No Rust for a unit before its oracle exists**, recorded by running the original.
2. **Leaf -> Root only.** A unit comes after everything it imports.
3. **Never edit fixtures, tests or thresholds to get green.** If the original looks wrong, reproduce it and tell the user.
4. **No stubs**: no `todo!()`, `unimplemented!()`, TODO/FIXME, fake data, empty handler.
5. **No `.unwrap()` in production.** A real invariant may use `.expect()` with `#[allow(clippy::expect_used)]` and `// INVARIANT:`.
6. **Dependencies only through `cargo add`.** Never type a version from memory.
7. **Copy, don't redesign.** Same assets, layout, texts, timings, quirks. A requested change is recorded as an intentional difference.
8. **Never claim what you did not run.** Report pending checks with the exact commands.

## Step 0: preflight (every session)
```bash
python3 <skill>/scripts/preflight.py <original-dir>   # `py` on Windows
```
It prints the detected stack, missing tools and which references to read. If `PORT_PLAN.md` already exists, this is a **resumed port**: read it, run the gate, and continue from the first unchecked unit. Never restart or re-record a locked oracle.

Ask the user only what the source cannot answer, once, together: target OS, scope (whole or part), and, for a UI or game, keep the web renderer or go fully native. Otherwise decide, write it in the plan and continue.

## Read before acting
| Situation | Read |
|---|---|
| Recording the oracle (every port) | `references/parity-oracle.md` |
| Final validation (every port) | `references/validation.md` |
| **Any game or real-time rendering** | `references/games.md` |
| Electron or web desktop | `references/electron-to-tauri.md` |
| C++ or Python source | `references/cpp-python-to-rust.md` |
| Anything with a UI | `references/ui-parity-check.md` |
| Windows effects, tray, hotkeys, processes | `references/windows-native.md` |
| "Faster / lighter" is a goal, or any game | `references/performance.md` |
| Choosing crates | `references/stack-map.md` |
| Before writing Rust; compiler fights | `references/rust-anti-patterns.md` |
| **No source code** (only `.exe` or an installed app) | `references/binary-to-rust.md`, REA |
| Task manager, monitor, explorer, system utility | `references/system-tools.md` |

## Workflow
Do not start a phase until the previous exit condition holds.

### 0. Inventory
- Read the source, skipping `node_modules/`, `target/`, `dist/`, `.git/`, virtualenvs.
- List every observable feature: screens, menus, shortcuts, IPC channels, CLI flags, files and save formats, network calls, env vars. For games also every entity, state, rule, sound and tuning constant.
- Copy `templates/PORT_PLAN.md`, and `templates/gitattributes` to `.gitattributes` (stops CRLF conversion from breaking locked fixtures).
- Exit: each item has a way to be verified.

### 1. Order
```bash
python3 <skill>/scripts/leaf_order.py <source-dir>
```
Port a printed `CYCLE` as one unit. Add by hand what static imports miss: IPC, dynamic imports, script-tag order and globals, FFI, scene files, config-driven loading, C#. For binaries, order by the call graph.
- Exit: queue filled, crate layout chosen (pure logic in its own library crate, rendering and OS in another).

### 2. Walking skeleton
Before the queue, prove the risky part end to end: window opens, one original asset renders, one IPC call or one input moves one thing, release build runs on the target. If the chosen engine cannot do something the original needs, change now.

### 3. Oracle
Cover success, error, empty, boundary and Unicode inputs. CLI and black-box targets: `scripts/record_cli.py`. Then:
```bash
python3 <skill>/scripts/verify_gate.py --lock-oracle
```
- Exit: fixtures came from the original, run twice with the same result, locked and committed.

### 4. Port loop (one unit at a time)
1. Write the parity test that loads the fixtures. See it fail.
2. Implement the unit completely.
3. `cargo check -p <crate>` after edits, then `cargo test -p <crate> <unit>`.
4. On mismatch, find the semantic difference. Never special-case a fixture.
5. All cases pass: mark `[x]`, note the pass count, commit. The app stays runnable.

**Stuck (same failure after 3 attempts):** stop editing. Print expected vs actual at the first divergence, add a probe to a *copy* of the original to record intermediate values, and compare step by step. Still stuck: leave it unchecked, write what you know under "Blocked", continue with units that do not depend on it, and tell the user.

### 5. UI, feel and integration
Follow `ui-parity-check.md`; games also follow the feel checklist in `games.md`.
- Exit: every state compared side by side, every action works, clean console.

### 6. Final gate
Copy `templates/eir.toml` to the root, declare each unit, fixture and exact test name, then:
```bash
python3 <skill>/scripts/verify_gate.py --root .
```
It must print `[PASS]`. `--skip-cargo` is never a pass. For `#[cfg(windows)]` code run it for Windows (`--target`). Then run the **release** binary and use it.

## Sources without code, and rights
Missing source is not a blocker. Follow `binary-to-rust.md`: triage, observe the running program, analyze with REA, write a spec marked CONFIRMED / INFERRED / UNKNOWN, then implement it. Only confirmed behavior becomes a fixture. Tell the user before installing large tools (JDK, Ghidra). Load a third party's game assets from the user's own installed copy; do not commit or redistribute them. Do not help bypass DRM, licensing or anti-cheat.

## Cargo
`cargo add <crate>` resolves the current release. If a reference API does not compile, read the docs of the version in `Cargo.lock` (`cargo doc -p <crate> --no-deps`). Do not guess signatures or downgrade blindly. Commit `Cargo.lock`.

## Delivery report
Units ported/total, fixtures passing/total, gate result, states compared, performance original vs port (if measured), intentional differences, what was not verified and why. Claim parity only for the verified scope.

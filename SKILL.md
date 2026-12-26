---
name: everything-in-rust
description: Rewrite, port, or rebuild existing software (Electron, JS/TS, Python, C++, or compiled closed-source binaries like .exe) as native Rust with 100% behavioral and visual parity. Use whenever the user asks to port, rewrite, migrate, convert or "make it in Rust", including partial ports of one module, moving an Electron app to Tauri, porting a native binary without source code, or making an app lighter or faster by replacing its runtime with Rust, even if the word "parity" never appears.
license: MIT
metadata:
  author: y4eq
  version: "2.3.0"
---

# Everything in Rust (EIR): parity-driven porting

The original program is the specification. Read it and run it; never rewrite it from memory or from its README.

## Hard stops

Breaking any of these invalidates the port, whatever the tests say.

1. **No Rust for a unit before its oracle exists.** Record real inputs and outputs from the original first.
2. **Leaf -> Root only.** A unit is ported after everything it imports. UI and entrypoints come last.
3. **Never edit the oracle or the test to get green.** No changed expected values, no wider tolerance, no `#[ignore]`, no deleted case. If the original looks wrong, reproduce it and tell the user.
4. **No stubs:** no `todo!()`, `unimplemented!()`, TODO/FIXME, fake data or empty handler.
5. **No `.unwrap()` in production code.** Propagate with `?`. A real invariant may use `.expect()` only with `#[allow(clippy::expect_used)]` and an `// INVARIANT:` comment.
6. **Dependencies only through `cargo add`.** Never type a version number from memory.
7. **The UI is copied, not redesigned.** Same assets, same layout, same texts. "Cleaner" or "more modern" is a regression — unless the user explicitly requests a visual change (e.g., acrylic/mica backdrop, theme tweak), which must be recorded as an intentional difference in the delivery report.
8. **Never claim what you did not run.** If you cannot run the original or see the UI here (no Windows, no display), say which checks are pending and hand the user the exact commands.

## Read before acting

| Situation | Read |
|---|---|
| Final validation and evidence (every port) | `references/validation.md` |
| Recording the oracle (every port) | `references/parity-oracle.md` |
| Electron or web-desktop source | `references/electron-to-tauri.md` |
| C++ or Python source | `references/cpp-python-to-rust.md` |
| Anything with a UI | `references/ui-parity-check.md` |
| Windows effects, tray, hotkeys, processes | `references/windows-native.md` |
| Choosing crates | `references/stack-map.md` |
| Before writing Rust, and when the compiler fights back | `references/rust-anti-patterns.md` |
| Compiled binary / closed-source target (no source code) | `references/binary-to-rust.md` + `reverse-engineer-anything` (REA) skill |

## Closed-source & binary targets (no source code)

Never refuse or stall a port just because source code is unavailable. Any shipped app (`.exe`, `.dll`, ELF, Mach-O, packaged/bundled app) can be ported:

1. **Invoke `reverse-engineer-anything` (REA)** to inspect PE/ELF/Mach-O headers, imports, strings, UI resources, and decompiled logic.
2. **Auto-install missing tooling:** If REA or a native engine (**Ghidra**) is not installed in the environment, download and configure them automatically (Java + latest Ghidra release + `rea-agents`) before proceeding, so the user does not have to set up dependencies manually.
3. **Use runtime + decompiled evidence as the spec:** Record real inputs, outputs, API calls, and UI screenshots from the running original binary to build the Phase 0 inventory and Phase 2 parity oracle.
4. **Preserve OS safety:** When porting system utilities (e.g. Windows inbox tools), build a standalone Rust binary and use safe redirection/launch mechanisms (such as IFEO or shortcuts) rather than overwriting OS-protected system files.

## Workflow

Each phase has an exit condition. Do not start the next one until it holds.

### 0. Inventory
- Read the source, skipping `node_modules/`, `target/`, `dist/`, `.git/` and virtualenvs.
- List every user-visible feature: screens, menus, shortcuts, IPC channels, CLI flags, files written, network calls, env vars.
- Exit: the list is in `PORT_PLAN.md` (copy `templates/PORT_PLAN.md`) and each item has a way to be verified.

### 1. Order
```bash
python3 <skill>/scripts/leaf_order.py <source-dir>   # use `python` or `py` on Windows
```
- Queue units in the printed order. A group printed as `CYCLE` is ported as one unit.
- The script reads static imports only. Add by hand: IPC channels, dynamic imports, FFI, config-driven loading.
- **Closed-source binaries:** skip `leaf_order.py`; build the leaf -> root queue from the REA/Ghidra call graph, imported libraries, and subsystem boundaries.
- Exit: the porting queue is filled and the target crate layout is chosen.

### 2. Oracle
```bash
python3 <skill>/scripts/verify_gate.py --lock-oracle   # after recording fixtures
```
- Cover success, error, empty, boundary and Unicode inputs for each unit.
- Exit: fixtures in `tests/fixtures/` were produced by running the original, and are locked and committed.

### 3. Port loop (one unit at a time)
1. Write the parity test that loads the fixtures. Run it and see it fail.
2. Implement the unit completely.
3. `cargo check -p <crate>` after each edit, then `cargo test -p <crate> <unit>`.
4. On mismatch, fix the Rust. Find the semantic difference; do not special-case the fixture.
5. Mark `[x]` only when every case of that unit passes.

Keep the app runnable between units.

### 4. UI and desktop integration
- Follow `references/ui-parity-check.md`: inventory assets, reuse them, capture the original and the port in the same states and sizes, compare.
- Exit: every screen and state in the plan has a side-by-side result, and every action works with a clean console.

### 5. Final gate
Copy `templates/eir.toml` to the project root. Declare each unit's fixture and exact Rust parity test name. Set UI scope and capture states explicitly. See `references/validation.md`. Review test assertions and recorder provenance manually.
```bash
python3 <skill>/scripts/verify_gate.py --root .
```
It checks stubs, unwrap/expect, ignored tests, oracle integrity, unchecked plan items, `clippy` and `cargo test`. It must print `[PASS]`. `--skip-cargo` is a quick scan, never a pass.

If code is behind `#[cfg(windows)]`, run the gate for Windows. Use `--target` with a configured test runner when cross-compiling. Both Clippy and tests use the selected target.

## Project rules (Cargo)

```bash
cargo init                      # or: cargo new --lib crates/<name>
cargo add <crate>               # resolves the newest stable release
cargo add tauri@2               # pin a major only when the guide targets it
cargo tree -d                   # after adding: look for duplicate majors
```
- If an API from a reference does not compile, read the docs of the version in `Cargo.lock` (`cargo doc -p <crate> --no-deps`). Do not guess another signature and do not downgrade blindly.
- While iterating, use `cargo check -p <crate>`. Leave clippy and release builds for milestones.

## Delivery report

State: units ported / total, fixtures passing / total, gate result, screens compared, what was not verified and why, and any intentional difference the user approved. Report parity only for the declared, verified scope. Passing the gate alone does not prove exhaustive parity.

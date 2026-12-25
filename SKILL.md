---
name: everything-in-rust
description: Rewrite, port, or rebuild existing applications (Electron, JS/TS, Python, C++) into native, high-performance Rust with 100% behavioral and UI parity. Use when the user asks to port, rewrite, migrate, optimize, or convert an app or codebase into Rust.
license: MIT
metadata:
  author: y4eq
  version: "1.0.0"
---

# Everything in Rust (EIR) — Parity-Driven Porting Protocol

Rebuild target software in idiomatic, fast Rust while preserving **100% behavioral and visual parity**. Never rewrite blindly or from memory.

## Non-Negotiable Rules
1. **Never Loosen a Verdict to Turn It Green:** Never alter expected test outputs, weaken assertions, or ignore edge cases to make a parity test pass.
2. **Front-Door & Leaf-to-Root Order:** Keep the app runnable at every step. Port leaf modules (no dependencies) first, integration layers second, and UI/CLI entrypoints last.
3. **Zero Stubs Policy:** Never leave `todo!()`, `unimplemented!()`, `// TODO`, or mock logic. Every ported unit must be complete.
4. **Cheap Compilation Loop:** While iterating on code, run `cargo check -p <crate>` only. Run `cargo clippy` and full `cargo build` only at the end of a milestone.
5. **Preserve Assets & UI:** For desktop/GUI apps, extract and reuse original assets, CSS, icons, and layouts instead of inventing generic UI.

## Step-by-Step Workflow

### Phase 1: Map & Setup
1. Inspect the source project (or unpacked archive/binary) and read `references/stack-map.md` to pick target Rust crates.
2. Create `PORT_PLAN.md` in the root using `templates/PORT_PLAN.md`, listing:
   - Original files/modules sorted from **leaf -> root**.
   - Target Rust crate layout (`Cargo.toml`).
   - Input/output oracle strategy.
3. Initialize the Rust project (`cargo init`) and add dependencies strictly via `cargo add <crate>` (never guess version numbers).

### Phase 2: Record Behavioral Oracle
1. If `rust-anything` is installed (verify via `rust-anything doctor`), use its record/brief workflow (`rust-anything brief <crate>`) and front-door pattern to capture real execution outputs.
2. Otherwise, create `tests/fixtures/` with real input payloads and exact expected outputs captured from running the original software.

### Phase 3: Incremental Porting Loop (Leaf -> Root)
For each unit in `PORT_PLAN.md`:
1. Implement the Rust unit (consult `references/rust-anti-patterns.md`).
2. Run `cargo check` and fix compiler errors immediately.
3. Run parity tests comparing Rust output byte-for-byte against the recorded oracle.
4. Mark `[x]` in `PORT_PLAN.md` only after 100% parity passes.

### Phase 4: Visual & Desktop Integration (If GUI/App)
1. For Electron/Web apps: Port backend/IPC logic to **Tauri v2** (`#[tauri::command]`) and reuse the extracted frontend HTML/CSS/JS assets directly.
2. For native Windows APIs (transparency, tray, hotkeys, DWM styling): Use `windows` (`windows-rs`) or Tauri window APIs.
3. Launch the built app, verify all screens/actions work without console errors, and compare visual layout against the original.

### Phase 5: Final Gate
Run `scripts/verify_gate.py` (or run manually):
- `cargo clippy --all-targets -- -D warnings`
- `cargo test`
- Confirm zero `todo!()`, `unimplemented!()`, or `TODO` comments remain in `src/`.

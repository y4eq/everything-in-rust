# PORT_PLAN.md — Everything in Rust (EIR)

## 1. Source Overview
- **Target App:** <Name & Original Stack>
- **Target Rust Architecture:** <Tauri v2 / CLI / Native GUI / Library>
- **Oracle Strategy:** <rust-anything / tests/fixtures/>

## 2. Dependency Crates (Install via `cargo add`)
- [ ] `<crate_1>`
- [ ] `<crate_2>`

## 3. Porting Queue (Strict Leaf -> Root Order)
### Leaf Modules (Zero internal dependencies)
- [ ] `src/<leaf_module>.rs` — Parity verified: [ ]

### Integration & Core Logic
- [ ] `src/<core_module>.rs` — Parity verified: [ ]

### Entrypoint & UI / IPC
- [ ] `src/main.rs` (or `src-tauri/src/lib.rs`) — Visual & behavioral parity verified: [ ]

## 4. Final Gate Checklist
- [ ] `cargo clippy --all-targets -- -D warnings` passes with 0 warnings
- [ ] `cargo test` passes 100%
- [ ] Zero `TODO`, `todo!()`, or `unimplemented!()` left in codebase

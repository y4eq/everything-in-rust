# Failure modes to avoid

## Faking success
| Temptation | Do instead |
|---|---|
| Change the expected value | Find which semantic differs and fix the Rust |
| `if input == "..." { return ... }` | Implement the rule, then add more cases |
| `#[ignore]`, `assert!(true)`, `assert!(result.is_ok())` only | Assert the full value or error |
| `Default::default()`, empty `Vec`, `Ok(())` as a placeholder | Implement it or report it as not done |
| `#![allow(..)]` to silence clippy | Fix the code; a local allow needs a reason |
| `unwrap_or_default()` on a real error | Propagate it: the original did not return empty data |

## Panics
```rust
// file: src/errors.rs
use anyhow::Context;
use std::path::Path;

// Not this: std::fs::read_to_string(path).unwrap().trim().parse().unwrap()
pub fn read_port(path: &Path) -> anyhow::Result<u16> {
    let text = std::fs::read_to_string(path)
        .with_context(|| format!("reading {}", path.display()))?;
    text.trim()
        .parse()
        .with_context(|| format!("invalid port in {}", path.display()))
}
```
`Option` -> `ok_or_else(..)?` or `let Some(x) = .. else { return .. };`. Also panics: `v[i]`, `&s[a..b]` inside a UTF-8 character, division by zero. Use `.get()` and checked operations on external data.

## Borrow checker
- Do not clone or wrap in `Rc<RefCell<_>>` just to silence an error. Ask who owns the value.
- No self-referential structs: store ids or indices.
- Take `&str` / `&[T]` in parameters; return owned values.

## Async
- No `std::thread::sleep`, blocking `std::fs` in hot paths or heavy CPU work in async tasks: use `tokio::time::sleep` or `spawn_blocking`.
- Do not hold a `std::sync::MutexGuard` across `.await`.
- Every spawned task needs an owner: keep the handle, handle its error, cancel it on exit.
- Do not call `block_on` inside a runtime.

## Cargo
- Never write a version by hand; use `cargo add`. No `"*"`.
- Keep the edition `cargo new` picked. Do not lower it to make old examples compile.
- Commit `Cargo.lock` for applications.

## "It compiles" is not done
`cargo check` proves types. Parity needs the fixtures, the UI comparison and a real run.

# Rust Anti-Patterns to Avoid

1. **Borrow Checker Fighting:** Do not create self-referential structs or pass mutable references across async boundaries. Use owned types, indices/IDs, or `Arc<Mutex<T>>` / `tokio::sync::mpsc` channels cleanly.
2. **Panic Traps:** Never use `.unwrap()` or `.expect()` on user input, network responses, or file I/O. Propagate errors with `?` and `anyhow::Context`.
3. **Sync Blocking in Async:** Never call `std::thread::sleep` or heavy `std::fs` inside a `tokio` async function; use `tokio::time::sleep` or `tokio::task::spawn_blocking`.
4. **Old Editions / Crates:** Always use `edition = "2021"` or `"2024"` in `Cargo.toml`. Never invent crate versions; run `cargo add <crate>` via terminal so Cargo resolves the latest compatible version automatically.
5. **Test Loosening:** Never modify expected fixture outputs to force a passing test when Rust output differs from the original software.

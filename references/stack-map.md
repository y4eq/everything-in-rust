# Stack map

Add with `cargo add`. Before adding a crate that is not listed, check it: `cargo info <crate>` (maintenance, features, `rust-version`). `cargo info` may show a pre-release as latest; `cargo add` picks the newest stable.

| Need | Crate | Notes |
|---|---|---|
| Electron / web desktop app | `tauri@2` | reuse the frontend |
| Tauri features | `tauri-plugin-{dialog,opener,global-shortcut,single-instance,window-state,store,updater,notification,clipboard-manager,autostart}@2` | |
| Native GUI, tool, overlay | `eframe` (egui), `iced`, `slint` | only when there is no HTML to reuse |
| 2D/3D renderer, game | `wgpu` + `winit`, or `bevy` | |
| Async | `tokio` | enable the features used, `full` only for apps that need it |
| HTTP client | `reqwest` | TLS is rustls by default since 0.13; the old `rustls-tls` feature is gone |
| HTTP server | `axum`, `tower-http` | |
| WebSocket | `tokio-tungstenite` | |
| JSON and config | `serde`, `serde_json`, `toml` | |
| Ordered map (JS object, Python dict) | `indexmap` | |
| CLI / TUI | `clap` (derive), `ratatui` | |
| SQLite | `rusqlite` (`bundled`) or `sqlx` | open the existing database, do not recreate its schema |
| Errors | `thiserror` (libraries, commands), `anyhow` (binaries) | |
| Logging | `tracing`, `tracing-subscriber` | |
| Date and time | `chrono` or `jiff` | compare formats and time zones in fixtures |
| Regex | `regex`; `fancy-regex` for look-around | |
| Parallel loops | `rayon` | |
| Secrets (`safeStorage`, `keytar`) | `keyring` | |
| App folders | `directories` | match the original paths exactly |
| Watch files (`chokidar`) | `notify` | |
| Terminal (`node-pty`) | `portable-pty` | |
| Screen capture / input | `xcap`, `enigo` | |
| Audio | `cpal`, `rodio` | |
| Serial port | `serialport` | |
| System info | `sysinfo` | |
| Win32, DWM, processes | `windows`; `windows-registry` for the registry | see `windows-native.md` |
| Tray / hotkey outside Tauri | `tray-icon`, `global-hotkey` | |
| Bridges during the port | `pyo3`, `cxx`, `napi` | |
| Tests | `insta`, `assert_cmd`, `proptest` | never auto-accept `insta` snapshots |

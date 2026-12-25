# EIR Official Stack Mapping

Use these modern, actively maintained crates instead of guessing:

- **Electron / Web Desktop App** -> `tauri` (v2) + `serde` + `serde_json` (reuse original frontend assets/CSS).
- **Native GUI / Overlay / Tool** -> `egui` (`eframe`) or `iced`.
- **2D/3D Game / Custom Renderer** -> `wgpu` + `winit` (or `bevy` for full ECS).
- **Async Runtime & Networking** -> `tokio` (full features) + `reqwest` (with `rustls-tls`).
- **HTTP Server / Local API** -> `axum` + `tower-http`.
- **CLI & Terminal UI** -> `clap` (derive) + `ratatui`.
- **SQLite / Local DB** -> `rusqlite` (with `bundled` feature) or `sqlx`.
- **Windows Native APIs (Win32, DWM, Registry, Processes)** -> `windows` (`windows-rs` official crate).
- **Error Handling** -> `anyhow` (for apps/binaries) and `thiserror` (for libraries).

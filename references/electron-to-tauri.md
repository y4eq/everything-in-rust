# Electron -> Tauri v2

## Contents
1. Extract 2. Inventory 3. Keep the frontend intact 4. Commands 5. API mapping 6. Frameless and transparent windows 7. Traps

The renderer (HTML/CSS/JS) is already the UI. Keep it byte for byte; replace only what is behind `preload.js`.

## 1. Extract
```bash
# Windows install: %LOCALAPPDATA%\Programs\<app>\resources\app.asar
npx @electron/asar list app.asar
npx @electron/asar extract app.asar original/
cp -r app.asar.unpacked/. original/     # native .node modules and binaries, if present
```
- Start at `original/package.json` -> `main`, then each `BrowserWindow({...})` and its `preload`.
- Also copy `resources/` files outside the asar (icons, sidecar binaries, `extraResources`).
- Minified bundles: format them (`npx prettier --write` on a **copy**) to read; ship the untouched files. Look for `*.map` files.
- `.jsc` (bytenode) cannot be read back. Treat it as a black box and record its behavior.
- `node_modules/`: do not read it. Check only the `package.json` of a dependency whose behavior you must reproduce.

## 2. Inventory
```bash
grep -rnE "ipcMain\.(handle|on|once)|ipcRenderer\.|contextBridge|webContents\.send" original --include=*.js --include=*.ts --exclude-dir=node_modules
grep -rnE "require\(['\"](fs|path|child_process|os|crypto|net|http)" original --exclude-dir=node_modules
grep -rnE "BrowserWindow|Tray|Menu\.|globalShortcut|dialog\.|shell\.|safeStorage|autoUpdater|protocol\." original --exclude-dir=node_modules
```
One row per channel in `PORT_PLAN.md`: channel, direction, args, result, errors, command name.

## 3. Keep the frontend intact
```bash
npm create tauri-app@latest          # or `cargo tauri init` inside the project
cargo add tauri@2 -F tray-icon       # inside src-tauri/
cargo add tauri-plugin-single-instance@2 serde -F serde/derive
cargo add serde_json thiserror
```
Copy the renderer output into `ui/` and point `frontendDist` at it. Then write **one** shim that exposes the same global as the preload, so no renderer file changes except one `<script>` tag added before the app's scripts.

Original preload:
```js
contextBridge.exposeInMainWorld("api", {
  loadNotes: () => ipcRenderer.invoke("notes:load"),
  saveNotes: (notes) => ipcRenderer.invoke("notes:save", notes),
  minimize: () => ipcRenderer.send("window:minimize"),
  onSaved: (cb) => ipcRenderer.on("notes:saved", (_e, n) => cb(n)),
});
```
Shim (`ui/bridge.js`, needs `"withGlobalTauri": true`):
```js
const { invoke } = window.__TAURI__.core;
const { listen } = window.__TAURI__.event;
// Electron rejects with an Error object; Tauri rejects with the serialized value.
const call = (cmd, args) => invoke(cmd, args).catch((e) => { throw new Error(e); });
window.api = {
  loadNotes: () => call("notes_load"),
  saveNotes: (notes) => call("notes_save", { notes }),
  minimize: () => call("window_minimize"),
  onSaved: (cb) => {
    const pending = listen("notes:saved", (event) => cb(event.payload));
    return () => pending.then((unlisten) => unlisten());
  },
};
```
Rules: JS argument keys are camelCase and Rust parameters snake_case (`{ filePath }` -> `file_path`). If the original error text was prefixed by `Error invoking remote method ...` and the UI shows or parses it, reproduce it in the shim.

## 4. Commands
```rust
// file: src-tauri/src/commands.rs
use serde::{Deserialize, Serialize};
use std::{fs, path::PathBuf, sync::Mutex};
use tauri::{AppHandle, Emitter, Manager, State, WebviewWindow};

/// The Electron `app.getName()`: keeps reading the files users already have.
const ELECTRON_APP_NAME: &str = "MyApp";

#[derive(Default)]
pub struct AppState {
    recent: Mutex<Vec<String>>,
}

#[derive(Debug, thiserror::Error)]
pub enum CmdError {
    #[error("{0}")]
    Io(#[from] std::io::Error),
    #[error("{0}")]
    Json(#[from] serde_json::Error),
    #[error("{0}")]
    Tauri(#[from] tauri::Error),
    #[error("state lock poisoned")]
    Poisoned,
}

impl Serialize for CmdError {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&self.to_string())
    }
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Note {
    id: String,
    updated_at: u64,
    body: String,
    /// Fields this port does not know about survive a load/save round trip.
    #[serde(flatten)]
    extra: serde_json::Map<String, serde_json::Value>,
}

fn notes_path(app: &AppHandle) -> Result<PathBuf, CmdError> {
    // %APPDATA%\MyApp on Windows. `app_data_dir()` would use the bundle identifier instead.
    Ok(app.path().data_dir()?.join(ELECTRON_APP_NAME).join("notes.json"))
}

#[tauri::command]
pub async fn notes_load(app: AppHandle) -> Result<Vec<Note>, CmdError> {
    let path = notes_path(&app)?;
    // File I/O leaves the async threads.
    tauri::async_runtime::spawn_blocking(move || match fs::read(path) {
        Ok(bytes) => Ok(serde_json::from_slice(&bytes)?),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(Vec::new()),
        Err(e) => Err(e.into()),
    })
    .await?
}

#[tauri::command]
pub async fn notes_save(app: AppHandle, notes: Vec<Note>) -> Result<(), CmdError> {
    let path = notes_path(&app)?;
    let count = notes.len();
    tauri::async_runtime::spawn_blocking(move || -> Result<(), CmdError> {
        if let Some(dir) = path.parent() {
            fs::create_dir_all(dir)?;
        }
        // Write then rename, so a crash cannot leave half a file.
        let tmp = path.with_extension("json.tmp");
        fs::write(&tmp, serde_json::to_vec_pretty(&notes)?)?;
        fs::rename(tmp, path)?;
        Ok(())
    })
    .await??;
    app.emit("notes:saved", count)?;
    Ok(())
}

#[tauri::command]
pub fn recent_add(state: State<'_, AppState>, path: String) -> Result<Vec<String>, CmdError> {
    let mut recent = state.recent.lock().map_err(|_| CmdError::Poisoned)?;
    recent.retain(|p| p != &path);
    recent.insert(0, path);
    recent.truncate(10);
    Ok(recent.clone())
}

#[tauri::command]
pub fn window_minimize(window: WebviewWindow) -> Result<(), CmdError> {
    Ok(window.minimize()?)
}
```
```rust
// file: src-tauri/src/lib.rs
mod commands;

use tauri::Manager;

pub fn run() -> tauri::Result<()> {
    tauri::Builder::default()
        // app.requestSingleInstanceLock(): register this plugin first.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(window) = app.get_webview_window("main")
                && let Err(e) = window.set_focus()
            {
                eprintln!("focus failed: {e}");
            }
        }))
        .manage(commands::AppState::default())
        // Only one invoke_handler counts: list every command here.
        .invoke_handler(tauri::generate_handler![
            commands::notes_load,
            commands::notes_save,
            commands::recent_add,
            commands::window_minimize,
        ])
        .run(tauri::generate_context!())
}
```
`src-tauri/src/main.rs`:
```rust
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() -> tauri::Result<()> {
    app_lib::run()
}
```

## 5. API mapping
| Electron | Tauri v2 |
|---|---|
| `ipcMain.handle` / `invoke` | `#[tauri::command]` / `invoke` |
| `ipcMain.on` / `send` (no reply) | command whose result is ignored |
| `webContents.send` | `app.emit` or `app.emit_to(label, ..)` + `listen` |
| `ipcRenderer.sendSync` | no equivalent: load once at startup into a JS cache |
| `dialog.*` | `tauri-plugin-dialog` |
| `shell.openExternal` / `openPath` | `tauri-plugin-opener` |
| `clipboard`, `Notification` | `tauri-plugin-clipboard-manager`, `tauri-plugin-notification` |
| `globalShortcut`, `Tray`, `Menu` | see `windows-native.md` |
| `electron-store` | read the same JSON file (see `notes_path`) |
| `safeStorage` | `keyring` crate; old ciphertext needs an explicit migration |
| `autoUpdater` | `tauri-plugin-updater` |
| `child_process` | `std::process::Command` or a Tauri sidecar |
| `BrowserWindow` bounds memory | `tauri-plugin-window-state` |
| `file://` in the renderer | `convertFileSrc` + `assetProtocol` scope |

Plugins and core window APIs called **from JS** need a permission in `src-tauri/capabilities/*.json`. Your own commands do not by default.

## 6. Frameless and transparent windows
Translate each `BrowserWindow` option; copy sizes exactly.
```json
{
  "productName": "MyApp",
  "identifier": "com.example.myapp",
  "build": { "frontendDist": "../ui" },
  "app": {
    "withGlobalTauri": true,
    "windows": [{
      "label": "main", "title": "MyApp",
      "width": 1100, "height": 720, "minWidth": 800, "minHeight": 560,
      "decorations": false, "transparent": true, "shadow": true,
      "windowEffects": { "effects": ["mica"] }
    }],
    "security": { "csp": null }
  }
}
```
- Keep the original CSP if it had one, adding `ipc: http://ipc.localhost` to `connect-src`. `null` is only for an app that had none.
- Effects show only where the page is transparent: keep `html, body { background: transparent }` if the original did. Use `effects` only if the original used `backgroundMaterial` or vibrancy.
- `-webkit-app-region: drag` -> add `data-tauri-drag-region` to those elements and allow `core:window:allow-start-dragging`. The attribute applies to the element clicked, not its children, so repeat it on non-interactive children.

`src-tauri/capabilities/default.json`:
```json
{
  "identifier": "default",
  "windows": ["main"],
  "permissions": ["core:default", "core:window:allow-start-dragging"]
}
```

## 7. Traps
- **Data loss:** `userData`, `localStorage`, IndexedDB and cookies live in Electron's profile. The new app has another origin and folder. Plan a migration and test it on a copy of a real profile.
- **Engine:** Windows uses WebView2 (Chromium), macOS and Linux use WebKit. Check `-webkit-` features, fonts and media codecs on each target.
- **Node in the renderer** (`nodeIntegration: true`): every `require` there is a hidden IPC channel. Add them to the inventory.
- `window.open`, drag and drop of files, context menus and default shortcuts (Ctrl+R, F12, zoom) behave differently. Test each one.

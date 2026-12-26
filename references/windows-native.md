# Windows native with `windows-rs`

## Contents
1. Setup 2. DWM effects 3. Global hotkeys 4. Tray 5. Processes 6. Tauri tray and hotkey

Prefer a framework API (Tauri, `window-vibrancy`, `tray-icon`, `global-hotkey`, `sysinfo`) when it gives the same behavior. Use raw Win32 for what they do not cover.

## 1. Setup
```bash
cargo add windows --target 'cfg(windows)' -F Win32_Foundation,Win32_Graphics_Dwm,Win32_UI_WindowsAndMessaging,Win32_UI_Input_KeyboardAndMouse,Win32_System_Threading,Win32_System_Diagnostics_ToolHelp
cargo add anyhow
cargo add tray-icon --target 'cfg(windows)'
```
"Function not found" almost always means a missing feature: each API page on docs.rs lists the one it needs. `windows-rs` changes signatures between releases, so trust the compiler and the docs of the locked version over memory. Gate these modules with `#[cfg(windows)]`.

Keep `unsafe` blocks small, each with a `// SAFETY:` line. Every handle gets an owner that closes it in `Drop`.

## 2. DWM effects (Windows 11 22H2+ for backdrops)
```rust
// file: src/dwm.rs
use anyhow::Context;
use windows::core::BOOL;
use windows::Win32::Foundation::HWND;
use windows::Win32::Graphics::Dwm::{
    DwmSetWindowAttribute, DWMSBT_MAINWINDOW, DWMSBT_TRANSIENTWINDOW,
    DWMWA_SYSTEMBACKDROP_TYPE, DWMWA_USE_IMMERSIVE_DARK_MODE,
    DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND, DWMWINDOWATTRIBUTE,
};

#[derive(Clone, Copy)]
pub enum Backdrop {
    Mica,
    Acrylic,
}

fn set<T>(hwnd: HWND, attribute: DWMWINDOWATTRIBUTE, value: &T) -> windows::core::Result<()> {
    // SAFETY: `value` is a live reference and the size passed is exactly its size.
    unsafe {
        DwmSetWindowAttribute(
            hwnd,
            attribute,
            std::ptr::from_ref(value).cast(),
            size_of::<T>() as u32,
        )
    }
}

/// `hwnd` must be a window owned by this process.
pub fn style_window(hwnd: HWND, backdrop: Backdrop, dark: bool) -> anyhow::Result<()> {
    let kind = match backdrop {
        Backdrop::Mica => DWMSBT_MAINWINDOW,
        Backdrop::Acrylic => DWMSBT_TRANSIENTWINDOW,
    };
    set(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, &BOOL::from(dark)).context("dark title bar")?;
    set(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, &DWMWCP_ROUND).context("rounded corners")?;
    set(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, &kind).context("backdrop needs Windows 11 22H2")?;
    Ok(())
}
```
On older Windows the call fails: keep the original's solid background as fallback and log the error. Do not fake blur with a screenshot.

## 3. Global hotkeys
`RegisterHotKey` delivers to the thread that registered it, so that thread must pump messages.
```rust
// file: src/hotkey.rs
use anyhow::Context;
use std::sync::mpsc;
use std::thread;
use windows::Win32::Foundation::{LPARAM, WPARAM};
use windows::Win32::System::Threading::GetCurrentThreadId;
use windows::Win32::UI::Input::KeyboardAndMouse::{
    RegisterHotKey, UnregisterHotKey, HOT_KEY_MODIFIERS, MOD_NOREPEAT,
};
use windows::Win32::UI::WindowsAndMessaging::{
    GetMessageW, PostThreadMessageW, MSG, WM_HOTKEY, WM_QUIT,
};

pub struct Hotkey {
    thread_id: u32,
    worker: Option<thread::JoinHandle<()>>,
}

impl Hotkey {
    /// Fails if another program already owns the combination.
    pub fn register(
        modifiers: HOT_KEY_MODIFIERS,
        virtual_key: u32,
        on_press: impl Fn() + Send + 'static,
    ) -> anyhow::Result<Self> {
        let (ready_tx, ready_rx) = mpsc::channel();
        let worker = thread::spawn(move || {
            const ID: i32 = 1;
            // SAFETY: no window handle is passed; the hotkey belongs to this thread.
            let registered =
                unsafe { RegisterHotKey(None, ID, modifiers | MOD_NOREPEAT, virtual_key) };
            let ok = registered.is_ok();
            // SAFETY: plain query of the current thread.
            let id = unsafe { GetCurrentThreadId() };
            if ready_tx.send(registered.map(|()| id)).is_err() || !ok {
                return;
            }
            let mut msg = MSG::default();
            // SAFETY: `msg` outlives the call. 0 means WM_QUIT and -1 means error.
            while unsafe { GetMessageW(&mut msg, None, 0, 0) }.0 > 0 {
                if msg.message == WM_HOTKEY {
                    on_press();
                }
            }
            // SAFETY: same thread that registered it.
            if let Err(e) = unsafe { UnregisterHotKey(None, ID) } {
                eprintln!("unregister hotkey: {e}");
            }
        });
        let thread_id = ready_rx
            .recv()
            .context("hotkey thread died")?
            .context("RegisterHotKey")?;
        Ok(Self { thread_id, worker: Some(worker) })
    }
}

impl Drop for Hotkey {
    fn drop(&mut self) {
        // SAFETY: the message queue exists because registration succeeded.
        let posted = unsafe { PostThreadMessageW(self.thread_id, WM_QUIT, WPARAM(0), LPARAM(0)) };
        if let (Ok(()), Some(worker)) = (posted, self.worker.take())
            && worker.join().is_err()
        {
            eprintln!("hotkey thread panicked");
        }
    }
}
```
Usage: `Hotkey::register(MOD_CONTROL | MOD_SHIFT, u32::from(b'K'), || ..)?`. Keep the value alive.

## 4. Tray without Tauri
`tray-icon` also needs a message loop on the thread that created it. With `winit`/`eframe`, use their loop instead of this one.
```rust
// file: src/tray.rs
use tray_icon::menu::{Menu, MenuEvent, MenuItem};
use tray_icon::{Icon, TrayIconBuilder};
use windows::Win32::UI::WindowsAndMessaging::{
    DispatchMessageW, GetMessageW, TranslateMessage, MSG,
};

/// Blocks until "Quit" is chosen. `rgba` holds width * height * 4 bytes from the original icon.
pub fn run_tray(rgba: Vec<u8>, width: u32, height: u32, tooltip: &str) -> anyhow::Result<()> {
    let menu = Menu::new();
    let quit = MenuItem::new("Quit", true, None);
    menu.append(&quit)?;
    let _tray = TrayIconBuilder::new()
        .with_icon(Icon::from_rgba(rgba, width, height)?)
        .with_tooltip(tooltip)
        .with_menu(Box::new(menu))
        .build()?;

    let mut msg = MSG::default();
    // SAFETY: `msg` is valid for the whole loop.
    while unsafe { GetMessageW(&mut msg, None, 0, 0) }.0 > 0 {
        // SAFETY: `msg` was just filled by GetMessageW.
        unsafe {
            // The return value only says whether a character message was posted.
            let _ = TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
        if MenuEvent::receiver().try_iter().any(|e| e.id == *quit.id()) {
            break;
        }
    }
    Ok(())
}
```
Menu labels, order, separators and double-click behavior must match the original.

## 5. Processes
```rust
// file: src/process.rs
use anyhow::Context;
use std::os::windows::process::CommandExt;
use std::process::{Child, Command};
use windows::Win32::Foundation::{CloseHandle, ERROR_NO_MORE_FILES, HANDLE};
use windows::Win32::System::Diagnostics::ToolHelp::{
    CreateToolhelp32Snapshot, Process32FirstW, Process32NextW, PROCESSENTRY32W,
    TH32CS_SNAPPROCESS,
};
use windows::Win32::System::Threading::{
    OpenProcess, TerminateProcess, CREATE_NO_WINDOW, PROCESS_TERMINATE,
};

struct Owned(HANDLE);

impl Drop for Owned {
    fn drop(&mut self) {
        // SAFETY: the handle came from a successful call and is closed once.
        if let Err(e) = unsafe { CloseHandle(self.0) } {
            eprintln!("CloseHandle: {e}");
        }
    }
}

pub struct ProcessInfo {
    pub pid: u32,
    pub name: String,
}

pub fn list_processes() -> anyhow::Result<Vec<ProcessInfo>> {
    // SAFETY: no pointers involved.
    let snapshot = Owned(unsafe { CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0) }?);
    let mut entry = PROCESSENTRY32W {
        dwSize: size_of::<PROCESSENTRY32W>() as u32,
        ..Default::default()
    };
    let mut found = Vec::new();
    // SAFETY: the snapshot is open and `entry.dwSize` is set.
    let mut step = unsafe { Process32FirstW(snapshot.0, &mut entry) };
    while step.is_ok() {
        let len = entry.szExeFile.iter().position(|&c| c == 0).unwrap_or(entry.szExeFile.len());
        found.push(ProcessInfo {
            pid: entry.th32ProcessID,
            name: String::from_utf16_lossy(&entry.szExeFile[..len]),
        });
        // SAFETY: same invariants as above.
        step = unsafe { Process32NextW(snapshot.0, &mut entry) };
    }
    match step {
        Err(e) if e.code() != ERROR_NO_MORE_FILES.to_hresult() => Err(e).context("process list"),
        _ => Ok(found),
    }
}

pub fn kill(pid: u32) -> anyhow::Result<()> {
    // SAFETY: OpenProcess validates the pid and returns an error otherwise.
    let process = Owned(unsafe { OpenProcess(PROCESS_TERMINATE, false, pid) }.context("open")?);
    // SAFETY: the handle has PROCESS_TERMINATE access.
    unsafe { TerminateProcess(process.0, 1) }.context("terminate")
}

/// `child_process.spawn(.., { windowsHide: true })`
pub fn spawn_hidden(program: &str, args: &[&str]) -> std::io::Result<Child> {
    Command::new(program)
        .args(args)
        .creation_flags(CREATE_NO_WINDOW.0)
        .spawn()
}
```
Pass arguments as a list, never through `cmd /C` with a concatenated string. Elevation errors (access denied) must reach the UI the way the original showed them.

## 6. Tauri tray and hotkey
```bash
cargo add tauri@2 -F tray-icon
cargo add tauri-plugin-global-shortcut@2
```
Call `shell::install(app)?` from `.setup(|app| { shell::install(app)?; Ok(()) })`.
```rust
// file: src-tauri/src/shell.rs
use tauri::menu::{Menu, MenuItem};
use tauri::tray::TrayIconBuilder;
use tauri::{App, AppHandle, Manager};
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};

fn show_main(app: &AppHandle) {
    let Some(window) = app.get_webview_window("main") else {
        return;
    };
    if let Err(e) = window.show().and_then(|()| window.set_focus()) {
        eprintln!("show window: {e}");
    }
}

pub fn install(app: &App) -> Result<(), Box<dyn std::error::Error>> {
    let open = MenuItem::with_id(app, "open", "Open", true, None::<&str>)?;
    let quit = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
    let menu = Menu::with_items(app, &[&open, &quit])?;
    let icon = app.default_window_icon().ok_or("bundle icon missing")?.clone();
    TrayIconBuilder::new()
        .icon(icon)
        .menu(&menu)
        .on_menu_event(|app, event| match event.id().as_ref() {
            "open" => show_main(app),
            "quit" => app.exit(0),
            _ => {}
        })
        .build(app)?;

    let toggle = Shortcut::new(Some(Modifiers::CONTROL | Modifiers::SHIFT), Code::KeyK);
    app.handle().plugin(
        tauri_plugin_global_shortcut::Builder::new()
            .with_handler(move |app, shortcut, event| {
                if shortcut == &toggle && event.state() == ShortcutState::Pressed {
                    show_main(app);
                }
            })
            .build(),
    )?;
    app.global_shortcut().register(toggle)?;
    Ok(())
}
```

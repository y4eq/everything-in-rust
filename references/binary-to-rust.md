# Binary to Rust (Closed-Source Targets)

Use this guide when the original application is a compiled binary (`.exe`, `.dll`, ELF, Mach-O, or packaged bundle) without available source code.

## 1. Environment & Tooling

- Invoke the `reverse-engineer-anything` (REA) skill to inspect headers, imports, exports, strings, and decompiled functions.
- If **Ghidra** or **REA** (`rea-agents`) is missing, install and configure them automatically before starting analysis (Java JDK + latest Ghidra release + `rea-agents`).

## 2. Inventory & Resource Extraction

Before writing Rust, extract everything shipped inside the binary:

- **Windows PE (`.exe`/`.dll`):** Inspect PE imports (`kernel32`, `ntdll`, `user32`, `dwmapi`, `pdh`, etc.), manifests (DPI awareness, elevation/UAC), version info, string tables, and embedded icons/dialogs.
- **ELF / Mach-O:** Inspect dynamic libraries (`ldd` / `otool -L`), exported symbols, embedded assets, and Info.plist/entitlements.
- **Runtime behavior:** Launch the original binary and capture screenshots of every screen/tab/dialog, CLI flags, exit codes, registry/config files read or written, and IPC/network calls.

## 3. Leaf -> Root Ordering Without Source

Skip `leaf_order.py`. Derive the porting queue from the REA/Ghidra call graph and subsystem boundaries:

1. **Data types & OS bindings** (structs, constants, `windows-rs` / `libc` wrappers).
2. **Core logic & data collectors** (parsers, state machines, system queries).
3. **Persistence & OS integration** (config, registry, hotkeys, tray, elevation).
4. **UI & entrypoints** (windows, tabs, menus, dialogs, rendering).

## 4. Behavioral Oracle

When source functions are stripped or unnamed, treat the **observable behavior** as the oracle:

- Record real inputs/outputs, API return mappings, formatting rules, and error states from the running original.
- Capture side-by-side UI screenshots in matching window sizes and states.
- If the user requested an intentional visual enhancement (e.g., acrylic/mica backdrop), preserve layout and functionality parity and document the visual change in the delivery report.

## 5. OS Safety for System Utilities

- Never overwrite OS-protected binaries (such as `C:\Windows\System32\*`).
- Ship a standalone Rust executable and use safe, reversible integration (e.g., *Image File Execution Options* debugger key, shortcuts, or PATH precedence) when the user wants to replace a built-in tool.

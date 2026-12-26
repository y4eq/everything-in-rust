# No source code: binary to Rust

## Contents
1. Triage 2. Tools (REA) 3. Black box first 4. Static analysis 5. Spec and evidence 6. Order 7. Rewrite 8. Limits and rights

The goal is not to decompile into Rust. It is to **write down what the program does, with evidence, then implement that specification**. Pasting translated pseudocode gives unreadable `unsafe` code with the wrong types.

## 1. Triage
`python3 <skill>/scripts/preflight.py <install-dir>` reports the binary kind. Take the cheapest route:

| Kind | Route |
|---|---|
| Electron (`app.asar`) | Extract the JavaScript: `electron-to-tauri.md`. No disassembler needed |
| .NET | Metadata and IL keep names and logic (REA static inspection, ILSpy). Much easier than native |
| PyInstaller | Extract the bundled bytecode, then `cpp-python-to-rust.md` |
| Java (`.jar`) | A Java decompiler |
| Go | Native, but function names usually survive |
| Native (C/C++/Delphi) | Sections 3 and 4 |
| Packed or obfuscated, DRM, anti-cheat | Stop. Black box only for your own software; never defeat protections |

## 2. Tools (REA)
[REA](https://github.com/morluto/rea) connects an agent to analysis tools. It does **not** decompile by itself: native binaries need Ghidra, Hopper or IDA. JavaScript and .NET static analysis need none. It requires Node.js 22.19+, 24.11+ or 26+.
```bash
npx rea-agents setup          # registers the MCP server; review and approve its changes, then restart the agent
npx skills add morluto/rea --skill reverse-engineer-anything
npx -y rea-agents@latest doctor
npx -y rea-agents@latest capabilities
npx -y rea-agents@latest analyze <target>
```
Also `inspect`, `search <target> "text"`, `function <target> <address>`, `xrefs`, `trace <target> "text"`. REA changes fast: trust `--help` over this list.

Before installing anything, tell the user what, from where and how big. **Windows:** REA's Ghidra support there is experimental; check `doctor`. If it fails, use Ghidra's own headless analyzer or GUI, or analyze on Linux/macOS. If no tool can run, continue with section 3 and say what could not be analyzed.

## 3. Black box first
The running program answers most questions more reliably than pseudocode.
1. **Screens:** capture every window, tab, menu, context menu, dialog and tooltip, at each state.
2. **Actions:** for each control, what changes on screen, on disk, in the registry, in processes.
3. **Watch it** (Sysinternals Process Monitor on Windows, `strace` on Linux): files, registry keys, child processes, network. API Monitor or ETW show which APIs feed a value.
4. **Resources:** icons, strings, dialogs, version info and manifest (DPI, elevation) from the PE; `Info.plist` on macOS; `ldd`/`otool -L` for libraries.
5. **CLI behavior:** `scripts/record_cli.py`.

## 4. Static analysis
Go from the outside in; never read the binary function by function.
1. Start from a visible string, imported API or resource id.
2. Follow `xrefs` to the function that uses it, then its callers and callees.
3. Name functions, structs and constants as you learn them.
4. Stop when the behavior is explained. Unrelated code is out of scope.

Pseudocode is a hypothesis: types, signedness, struct layouts and float order are often wrong. Read the instructions when a result disagrees. Check any formula with inputs you can also feed to the original.

## 5. Spec and evidence
Write `docs/spec/<feature>.md` before any Rust for it:
```markdown
## Process list: memory column
Behavior: shows private working set in MB, one decimal.
Source: API <name>, seen at <address / procmon line / capture file>
Confidence: CONFIRMED | INFERRED | UNKNOWN
Check: <how to compare original and port>
```
- `CONFIRMED`: observed in the running original. Only these become fixtures.
- `INFERRED`: from static reading. Find a test that confirms or kills it.
- `UNKNOWN`: list it and tell the user. Never fill it with a plausible guess.

## 6. Order (no `leaf_order.py`)
Data types and OS bindings -> pure logic and formatting -> data collectors -> persistence and OS integration -> UI -> entrypoint.

## 7. Rewrite
Implement from the spec, in safe idiomatic Rust, using public APIs (`windows` crate, see `windows-native.md`). Tools that show live system data also need `system-tools.md`.

## 8. Limits and rights
- Confirm the user may analyze the program (their own, permitted by its license, or lawful interoperability). The agent cannot judge the law: say so when unclear.
- A public repository must not contain the original's binaries, decompiled code, icons, fonts or other assets. Ship your code; load assets from the user's installed copy or draw your own. Do not use the vendor's trademark as the product name.
- Never overwrite OS-protected files. Ship a separate executable with reversible integration.
- Without source, parity covers what was observed. Say which features were never exercised.

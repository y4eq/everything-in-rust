# 🦀 Everything in Rust

**An agent skill that ports games and apps to Rust, and makes the agent prove it behaves like the original.**

[Português](README.pt-BR.md) · [Changelog](CHANGELOG.md) · [MIT](LICENSE)

"Rewrite this in Rust" usually ends with something that compiles, looks close and quietly does half the job. EIR gives the agent a protocol with checks it has to pass.

| Without a protocol | With EIR |
|---|---|
| Rewrites from memory | Records the running original first |
| Changes the test until it is green | Fixtures are hash-locked |
| `todo!()` and placeholder data | The gate rejects stubs |
| "Looks done" | Named parity tests and screenshot comparison |

## Install
```bash
npx skills add y4eq/everything-in-rust
```
Or copy the folder into `~/.claude/skills/` or `~/.agents/skills/`.

Then ask your agent:

> Port this game to Rust with everything-in-rust. The original is in `original/`.

## What it can take on

| Source | Guide |
|---|---|
| Canvas, pygame, SDL and Godot games | [games](references/games.md) |
| Electron apps | [Electron to Tauri](references/electron-to-tauri.md) |
| Python and C++ | [semantics traps](references/cpp-python-to-rust.md) |
| Only an `.exe`, no source | [binary to Rust](references/binary-to-rust.md), with [REA](https://github.com/morluto/rea) |
| Task managers and monitors | [system tools](references/system-tools.md) |

## How it works
`preflight → inventory → leaf-to-root order → walking skeleton → record the original → port one unit at a time → UI and feel → final gate`

The rules live in [SKILL.md](SKILL.md); details load only when needed.

## Requirements
Rust with Clippy, Python 3.11+, and Pillow for screenshot comparison. Binary analysis also needs REA and, for native code, Ghidra, Hopper or IDA.

## Honest limits
Passing the gate proves parity for the behavior you recorded, not for everything the program can do. Review the tests. Only port software you are allowed to, and never publish someone else's assets or decompiled code.

## Contributing
Ported something with it? Open an issue with what you ported and where the agent got stuck. Those reports are what improve the skill.

Tests: `python -m unittest discover -s tests -v`

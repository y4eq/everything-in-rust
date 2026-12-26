# PORT_PLAN.md: Everything in Rust

## 1. Source
- App:
- Original stack and version:
- Where the original lives (read-only, e.g. `original/`):
- How to run the original:
- Target OS:
- Target: <Tauri v2 / CLI / native GUI / library>

## 2. Feature inventory
| Feature (screen, IPC channel, command, file, network call) | Verified by |
|---|---|
|  |  |

## 3. Oracle
- Recorder command:
- Fixtures: `tests/fixtures/` (locked with `verify_gate.py --lock-oracle`)
- Nondeterministic values and how they are injected:
- Float tolerance: none
- Intentional differences approved by the user: none

## 4. Porting queue (Leaf -> Root, from `leaf_order.py`)
<!-- gate:must-be-checked -->
### Leaf units (no internal imports)
- [ ] `<original>` -> `<rust>`: fixtures `<file>`, 0/0 pass

### Core and integration
- [ ] `<original>` -> `<rust>`: fixtures `<file>`, 0/0 pass

### Entrypoint, IPC, UI
- [ ] `<original>` -> `<rust>`: fixtures or manual steps
<!-- /gate -->

## 5. UI and desktop parity
For projects without UI, remove this entire gate block and set ui.enabled = false in eir.toml.
<!-- gate:must-be-checked -->
- [ ] Assets reused: fonts, icons, CSS, images, shaders, sounds
- [ ] Each screen and state compared at the same size (list them)
- [ ] Window: size, minimum size, frameless/transparency, drag, maximize, remembered position
- [ ] Tray, menus, global shortcuts, single instance
- [ ] Existing user data opens in the port
<!-- /gate -->

## 6. Not verified
- <check, why it could not run here, command for the user>

## 7. Final gate
`python3 <skill>/scripts/verify_gate.py --root .` prints `[PASS]`.

# Changelog

## 2.2.0

- Add support for closed-source and compiled binary targets (`.exe`, ELF, Mach-O) by routing through `reverse-engineer-anything` (REA).
- Instruct the agent to automatically install and configure Ghidra and REA when missing, removing manual setup friction.
- Clarify how runtime + decompiled evidence serve as the specification and parity oracle when source code is unavailable.

## 2.1.0

- Require named parity tests and declared fixtures in eir.toml.
- Apply the selected Cargo target to both Clippy and tests.
- Compare declared UI captures and validate missing states.
- Support non-UI projects in the port plan.
- Add automated tests for the gate, dependency ordering and image comparison.

## 2.0.0

- Introduce parity oracles, dependency ordering, visual checks and platform-specific porting references.

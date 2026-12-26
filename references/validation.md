# Validation evidence

Copy templates/eir.toml to eir.toml in the port root. Declare every ported unit, its fixture and the exact Rust test name. cargo_root is relative to the port root and must identify a Cargo root. Test names are scoped per Cargo root.

Each test must load the declared fixture and compare actual behavior to the recorded result, including error cases. Review the test source and fixture provenance. The gate checks that the named test ran exactly once and passed. It cannot establish that assertions are meaningful or that the fixture was produced by the original.

For UI projects list all required state filenames in ui.states. Capture both applications with matching data, DPI, theme and dimensions. The gate compares PNGs with zero pixel tolerance. If rendering differences require tolerance, document and approve a comparison policy before changing the gate. Review native window chrome and interactions separately.

For projects without UI set [ui] enabled = false, and remove the entire UI gate block from PORT_PLAN.md. For partial ports declare only the agreed scope and list exclusions in the plan.

Run the full gate after committing fixtures and reviewing tests. Cross-target tests require a working runner for the target. A successful gate supports the declared scope only. It cannot prove exhaustive parity.


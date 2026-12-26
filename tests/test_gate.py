"""Run with python -m unittest discover -s tests (requires Rust and Clippy)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
GATE = SCRIPTS / "verify_gate.py"


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "src").mkdir()
        (self.root / "tests/fixtures").mkdir(parents=True)
        (self.root / "Cargo.toml").write_text(
            '[package]\nname = "eir_example"\nversion = "0.1.0"\nedition = "2021"\n', encoding="utf-8")
        (self.root / "src/lib.rs").write_text(
            '#[cfg(test)]\nmod tests {\n'
            '    #[test]\n    fn parity() {\n'
            '        assert_eq!(2 + 2, include_str!("../tests/fixtures/value.txt").trim().parse::<i32>().unwrap());\n'
            '    }\n}\n', encoding="utf-8")
        (self.root / "tests/fixtures/value.txt").write_text("4", encoding="utf-8")
        (self.root / "PORT_PLAN.md").write_text(
            '<!-- gate:must-be-checked -->\n- [x] double\n<!-- /gate -->\n', encoding="utf-8")
        self.config("tests::parity")
        result = self.gate("--lock-oracle")
        self.assertEqual(result.returncode, 0, result.stdout)

    def config(self, test):
        (self.root / "eir.toml").write_text(
            f'[[units]]\ncargo_root = "."\ntest = "{test}"\nfixture = "tests/fixtures/value.txt"\n'
            '[ui]\nenabled = false\n', encoding="utf-8")

    def gate(self, *args):
        return subprocess.run([sys.executable, str(GATE), "--root", str(self.root), *args],
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env={**os.environ, "CARGO_NET_OFFLINE": "true"})

    def test_full_pass(self):
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("[PASS]", result.stdout)

    def test_missing_named_test(self):
        self.config("tests::missing")
        result = self.gate()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("parity test must run exactly once", result.stdout)

    def test_changed_fixture(self):
        (self.root / "tests/fixtures/value.txt").write_text("5", encoding="utf-8")
        result = self.gate("--skip-cargo")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("oracle changed after lock", result.stdout)

    def test_partial_never_passes(self):
        result = self.gate("--skip-cargo")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("[PARTIAL]", result.stdout)

    @unittest.skipUnless(os.environ.get("EIR_TEST_TARGET"), "set EIR_TEST_TARGET for cross-target test")
    def test_explicit_target(self):
        target = os.environ["EIR_TEST_TARGET"]
        result = self.gate("--target", target)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"cargo test --workspace --target {target}", result.stdout)

    def test_missing_ui_capture(self):
        for name in ("original", "port"):
            (self.root / name).mkdir()
        (self.root / "eir.toml").write_text(
            '[[units]]\ncargo_root = "."\ntest = "tests::parity"\nfixture = "tests/fixtures/value.txt"\n'
            '[ui]\nenabled = true\noriginal = "original"\nport = "port"\nstates = ["home.png"]\n',
            encoding="utf-8")
        result = self.gate()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("UI captures", result.stdout)


if __name__ == "__main__":
    unittest.main()


import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import eir_evidence  # noqa: E402
import leaf_order  # noqa: E402
import preflight  # noqa: E402
import verify_gate  # noqa: E402


class V3Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def record(self, code):
        self.write("tool.py", code)
        self.write("cases.json", json.dumps([{"name": "a", "stdin": "ação"}]))
        out = self.root / "out.json"
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "record_cli.py"), "cases.json", "out.json",
             "--", sys.executable, "tool.py"], cwd=self.root, capture_output=True)
        return result.returncode, out

    def test_record_cli(self):
        code, out = self.record("import sys; open('r.txt','wb').write(sys.stdin.buffer.read())")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))[0]["ok"]["files"], {"r.txt": "ação"})

    def test_record_cli_refuses_random_output(self):
        code, out = self.record("import uuid; print(uuid.uuid4())")
        self.assertEqual(code, 1)
        self.assertFalse(out.exists())

    def test_fake_checks_are_rejected(self):
        self.write("src/lib.rs", '#[test]\nfn t() { assert!(true); }\n'
                                 'fn f() { panic!("not implemented"); }\n'
                                 '// panic!("not implemented") in a comment is fine\n')
        problems, _ = verify_gate.scan_sources(self.root)
        self.assertEqual(len(problems), 2, problems)

    def test_unused_and_empty_fixture(self):
        self.write("src/lib.rs", "fn f() {}")
        self.write("tests/fixtures/move.json", "[]")
        self.assertTrue(verify_gate.check_fixture_use(self.root, [{"fixture": "tests/fixtures/move.json"}]))
        self.write("eir.toml", '[[units]]\ncargo_root="."\ntest="t"\nfixture="tests/fixtures/move.json"\n'
                               '[ui]\nenabled=false\n')
        self.assertIn("empty fixture", eir_evidence.check_evidence(self.root)[0][0])

    def test_tolerance_needs_reason(self):
        self.write("tests/fixtures/a.txt", "1")
        (self.root / "o").mkdir()
        (self.root / "p").mkdir()
        base = ('[[units]]\ncargo_root="."\ntest="t"\nfixture="tests/fixtures/a.txt"\n[ui]\nenabled=true\n'
                'original="o"\nport="p"\nstates=["h.png"]\nmax_percent=1\n')
        self.write("eir.toml", base)
        self.assertIn("tolerance_reason", eir_evidence.check_evidence(self.root)[0][0])
        self.write("eir.toml", base + 'tolerance_reason="antialiasing"\n')
        self.assertEqual(eir_evidence.check_evidence(self.root)[0], [])

    def test_tsconfig_alias_lua_and_preflight(self):
        self.write("tsconfig.json", '{"compilerOptions":{"paths":{"@/*":["./src/*"]}}}')
        main = self.write("src/main.ts", 'import {a} from "@/math"; import "three";')
        math = self.write("src/math.ts", "export const a = 1;")
        files = leaf_order.collect(self.root)
        self.assertEqual(leaf_order.dependencies(main, self.root, files, leaf_order.aliases(self.root)), {math})
        lua = self.write("main.lua", 'local p = require("game.player")')
        player = self.write("game/player.lua", "return {}")
        self.assertEqual(leaf_order.dependencies(lua, self.root, leaf_order.collect(self.root)), {player})
        self.write("game.js", "c.getContext('2d'); requestAnimationFrame(loop)")
        self.assertIn("games.md", preflight.detect(self.root)[1])

    def test_binary_kinds(self):
        def pe(clr):
            data = bytearray(512)
            data[:2], data[0x3C], data[0x80:0x84] = b"MZ", 0x80, b"PE\0\0"
            optional = 0x80 + 24
            data[optional:optional + 2] = (0x20B).to_bytes(2, "little")
            data[optional + 108] = 16
            data[optional + 112 + 14 * 8] = clr
            path = self.root / f"app{clr}.exe"
            path.write_bytes(bytes(data))
            return path

        self.assertEqual(preflight.binary_kind(pe(1)), ".NET binary")
        self.assertEqual(preflight.binary_kind(pe(0)), "native binary")
        self.assertIn("binary-to-rust.md", preflight.detect(self.root)[1])


if __name__ == "__main__":
    unittest.main()

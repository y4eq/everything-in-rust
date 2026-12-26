import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class HelperTests(unittest.TestCase):
    def test_leaf_order_and_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "root.js").write_text('import "./a";', encoding="utf-8")
            (p / "a.js").write_text('import "./b";', encoding="utf-8")
            (p / "b.js").write_text('import "./a"; import "./leaf";', encoding="utf-8")
            (p / "leaf.js").write_text("export const n = 1;", encoding="utf-8")
            run = subprocess.run([sys.executable, str(SCRIPTS / "leaf_order.py"), tmp],
                                 capture_output=True, text=True, check=True)
            lines = run.stdout.splitlines()
            self.assertIn("leaf.js", lines[0])
            self.assertIn("CYCLE", lines[1])
            self.assertIn("root.js", lines[2])

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow not installed")
    def test_visual_comparison(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for name in ("original", "port"):
                (p / name).mkdir()
                Image.new("RGB", (2, 2), "white").save(p / name / "home.png")
            cmd = [sys.executable, str(SCRIPTS / "visual_diff.py"),
                   str(p / "original"), str(p / "port"), "--out", str(p / "diff")]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            Image.new("RGB", (2, 2), "black").save(p / "port/home.png")
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
            (p / "port/home.png").unlink()
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)


if __name__ == "__main__":
    unittest.main()


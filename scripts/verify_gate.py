import os
import re
import subprocess
import sys

FORBIDDEN_PATTERNS = [
    re.compile(r"\btodo!\s*\("),
    re.compile(r"\bunimplemented!\s*\("),
    re.compile(r"//\s*TODO\b", re.IGNORECASE),
]

def check_stubs(src_dir="src"):
    violations = []
    if not os.path.isdir(src_dir):
        print(f"[SKIP] Directory '{src_dir}' not found.")
        return violations
    for root, _, files in os.walk(src_dir):
        for fname in files:
            if fname.endswith(".rs"):
                fpath = os.path.join(root, fname)
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    for idx, line in enumerate(f, 1):
                        for pat in FORBIDDEN_PATTERNS:
                            if pat.search(line):
                                violations.append(f"{fpath}:{idx}: {line.strip()}")
    return violations

def run_cmd(cmd):
    print(f"[RUN] {' '.join(cmd)}")
    res = subprocess.run(cmd)
    return res.returncode == 0

def main():
    violations = check_stubs("src")
    if os.path.isdir("src-tauri/src"):
        violations.extend(check_stubs("src-tauri/src"))

    if violations:
        print("[FAIL] Forbidden stubs/TODOs found:")
        for v in violations:
            print("  -", v)
        sys.exit(1)

    if not run_cmd(["cargo", "clippy", "--all-targets", "--", "-D", "warnings"]):
        print("[FAIL] cargo clippy failed.")
        sys.exit(1)

    if not run_cmd(["cargo", "test"]):
        print("[FAIL] cargo test failed.")
        sys.exit(1)

    print("[PASS] EIR Final Gate passed 100%!")

if __name__ == "__main__":
    main()

# Parity oracle: record the original before writing Rust

## Contents
1. What to record 2. Fixture format 3. Recorders 4. The Rust harness 5. Nondeterminism 6. rust-anything

## 1. What to record
Everything an outside observer can see: return values, error type and message, exit code, stdout/stderr, files written (bytes), HTTP requests sent, database state, events emitted and their order.

For each unit: normal, empty, boundary (0, -1, max), Unicode (accents, emoji, CJK), malformed input, missing file, and every `throw`/`raise` found in the source.

## 2. Fixture format
One JSON file per unit, `tests/fixtures/<unit>.json`:
```json
[
  { "name": "accent", "input": { "title": "Ação rápida" }, "ok": "acao-rapida" },
  { "name": "empty",  "input": { "title": "" },            "err": "title is empty" }
]
```
Binary outputs go in separate files referenced by name. Record with fake data: no real tokens, e-mails or user files.

## 3. Recorders
Run these **against the original**. Never hand-write an expected value.

JavaScript / TypeScript:
```js
// record.mjs: node record.mjs
import { writeFileSync, mkdirSync } from "node:fs";
import { slugify } from "../original/src/slug.js";

const inputs = [["accent", { title: "Ação rápida" }], ["empty", { title: "" }]];
const cases = inputs.map(([name, input]) => {
  try { return { name, input, ok: slugify(input.title) }; }
  catch (e) { return { name, input, err: e.message }; }
});
mkdirSync("tests/fixtures", { recursive: true });
writeFileSync("tests/fixtures/slug.json", JSON.stringify(cases, null, 2));
```

Electron main process (captures real IPC traffic while you click through the app). Paste temporarily, before any `ipcMain.handle` call:
```js
const { ipcMain, app } = require("electron");
const { appendFileSync } = require("node:fs");
const log = require("node:path").join(app.getPath("temp"), "ipc-oracle.jsonl");
const original = ipcMain.handle.bind(ipcMain);
ipcMain.handle = (channel, fn) => original(channel, async (event, ...args) => {
  try {
    const ok = await fn(event, ...args);
    appendFileSync(log, JSON.stringify({ channel, args, ok }) + "\n");
    return ok;
  } catch (e) {
    appendFileSync(log, JSON.stringify({ channel, args, err: e.message }) + "\n");
    throw e;
  }
});
```
Also wrap `ipcMain.on` and `webContents.send` if the app uses them. Review the log for secrets before committing.

Python:
```python
import json, pathlib
from original.slug import slugify

cases = []
for name, args in [("accent", ["Ação rápida"]), ("empty", [""])]:
    try:
        cases.append({"name": name, "input": {"title": args[0]}, "ok": slugify(*args)})
    except Exception as e:
        cases.append({"name": name, "input": {"title": args[0]}, "err": str(e)})
pathlib.Path("tests/fixtures/slug.json").write_text(
    json.dumps(cases, ensure_ascii=False, indent=2), encoding="utf-8")
```

C++: there is no reflection, so write a small `record.cpp` that links the original object files, calls each function with the case list and prints JSON. Compile it with the **same compiler and flags** as the shipped binary (float results can change with `-ffast-math`). If only the binary exists, drive it as a black box: args, stdin, files in, files out.

## 4. The Rust harness
```rust
// file: tests/parity.rs
use serde_json::{json, Value};
use std::{fs, path::Path};

fn run_parity(unit: &str, port: impl Fn(&Value) -> Result<Value, String>) -> Result<(), String> {
    let path = Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("tests/fixtures/{unit}.json"));
    let text = fs::read_to_string(&path).map_err(|e| format!("{}: {e}", path.display()))?;
    let cases: Vec<Value> = serde_json::from_str(&text).map_err(|e| e.to_string())?;
    if cases.is_empty() {
        return Err(format!("{unit}: zero cases is not a pass"));
    }
    let failures: Vec<String> = cases
        .iter()
        .filter_map(|case| {
            let got = match port(&case["input"]) {
                Ok(value) => json!({ "ok": value }),
                Err(message) => json!({ "err": message }),
            };
            let want = match case.get("err") {
                Some(err) => json!({ "err": err }),
                None => json!({ "ok": case["ok"] }),
            };
            (got != want).then(|| format!("{}: want {want}, got {got}", case["name"]))
        })
        .collect();
    if failures.is_empty() {
        Ok(())
    } else {
        Err(failures.join("\n"))
    }
}

#[test]
fn slug_matches_original() -> Result<(), String> {
    run_parity("slug", |input| {
        let title = input["title"].as_str().ok_or("title must be a string")?;
        my_port::slugify(title)
            .map(Value::from)
            .map_err(|e| e.to_string())
    })
}
```
`my_port` is your crate. The harness reports every failing case at once. Add `serde_json` with `cargo add --dev serde_json`.

Comparing `Value` ignores object key order. When the original's bytes matter (files, HTTP bodies, stdout), compare strings or bytes instead.

## 5. Nondeterminism
Declare these **before** porting, in `PORT_PLAN.md`:
- clock, random, UUIDs: inject them (`fn f(now: u64)`) so both sides receive the same value;
- unordered collections: sort only if the original order is itself random;
- floats: exact by default; a tolerance needs a written reason and is never raised to fix a failure.

Run the recorder twice. Anything that differs between the two runs is nondeterministic.

## 6. rust-anything (optional accelerator)
If installed, check with `rust-anything doctor`, and read `rust-anything help` for the installed version.
- One unit: `analyze` -> `bridge <repo> <unit>` -> `record <crate>` -> port `src/port.rs` -> `build` -> `diff` -> `gate`.
- Whole CLI or HTTP server: `app record . -- <command that runs the original>`, then `app replay . --build <port command>`.
- `brief <crate>` only summarizes an existing recording. It records nothing.

It does not test GUIs, and its language list does not include C++. Use the fixtures above there. Never pass `force` or `accept-*` flags to get past a check.

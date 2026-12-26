# C++ and Python -> idiomatic Rust

## Contents
1. Type mapping 2. Ownership (C++) 3. Shared state and threads 4. Python semantics that silently change output 5. Dynamic typing and exceptions 6. C++ traps 7. Porting piece by piece

Translate behavior, not syntax. A line-by-line transliteration of pointers or duck typing produces bad Rust that still misbehaves.

## 1. Type mapping
| Source | Rust |
|---|---|
| `unique_ptr<T>`, owning `T*` | `Box<T>` or plain `T` |
| `shared_ptr<T>` | `Arc<T>` (threads) / `Rc<T>`; only if ownership is truly shared |
| `weak_ptr<T>` | `Weak<T>` |
| non-owning `T*`, `const T&` | `&T`, `&mut T`, `Option<&T>` if nullable |
| pointer + length | slice `&[T]` |
| destructor / RAII | `Drop` |
| base class + virtual | `trait`; a closed set of subclasses -> `enum` |
| templates | generics |
| `std::map` / `unordered_map` / `dict` | `BTreeMap` / `HashMap` / `IndexMap` |
| `None`, sentinel `-1`, `nullptr` | `Option<T>` |
| exceptions | `Result<T, E>` with a `thiserror` enum |
| list comprehension, `<algorithm>` | iterator chains |

## 2. Ownership
Parent/child pointers and graphs become an arena with indices, not `Rc<RefCell<..>>` everywhere.
```rust
// file: src/tree.rs
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct NodeId(usize);

struct Node {
    name: String,
    parent: Option<NodeId>,
    children: Vec<NodeId>,
}

#[derive(Default)]
pub struct Tree {
    nodes: Vec<Node>,
}

impl Tree {
    pub fn add(&mut self, name: impl Into<String>, parent: Option<NodeId>) -> NodeId {
        let id = NodeId(self.nodes.len());
        self.nodes.push(Node { name: name.into(), parent, children: Vec::new() });
        if let Some(p) = parent.and_then(|p| self.nodes.get_mut(p.0)) {
            p.children.push(id);
        }
        id
    }

    pub fn path(&self, id: NodeId) -> String {
        let mut names: Vec<&str> =
            std::iter::successors(self.nodes.get(id.0), |n| {
                n.parent.and_then(|p| self.nodes.get(p.0))
            })
            .map(|n| n.name.as_str())
            .collect();
        names.reverse();
        names.join("/")
    }

    pub fn child_count(&self, id: NodeId) -> usize {
        self.nodes.get(id.0).map_or(0, |n| n.children.len())
    }
}
```
If nodes are removed, use `slotmap` so a stale id cannot point at a new node.

## 3. Shared state and threads
```rust
// file: src/worker.rs
use std::sync::{mpsc, Arc, Mutex};
use std::thread;

#[derive(Debug, thiserror::Error)]
pub enum WorkerError {
    #[error("counter lock poisoned")]
    Poisoned,
    #[error("worker thread panicked")]
    Panicked,
    #[error("worker is gone")]
    Closed,
}

/// `std::mutex` next to the data becomes `Mutex<T>` around the data.
pub fn count_words(lines: Vec<String>, workers: usize) -> Result<usize, WorkerError> {
    let total = Arc::new(Mutex::new(0usize));
    let (tx, rx) = mpsc::channel::<String>();
    let rx = Arc::new(Mutex::new(rx));

    let handles: Vec<_> = (0..workers.max(1))
        .map(|_| {
            let (rx, total) = (Arc::clone(&rx), Arc::clone(&total));
            thread::spawn(move || -> Result<(), WorkerError> {
                loop {
                    // The receiver lock is released at the end of this statement.
                    let next = rx.lock().map_err(|_| WorkerError::Poisoned)?.recv();
                    let Ok(line) = next else { return Ok(()) };
                    let n = line.split_whitespace().count();
                    *total.lock().map_err(|_| WorkerError::Poisoned)? += n;
                }
            })
        })
        .collect();

    for line in lines {
        tx.send(line).map_err(|_| WorkerError::Closed)?;
    }
    drop(tx); // closes the channel so workers stop

    for handle in handles {
        handle.join().map_err(|_| WorkerError::Panicked)??;
    }
    let result = *total.lock().map_err(|_| WorkerError::Poisoned)?;
    Ok(result)
}
```
Simpler cases: `std::thread::scope` borrows without `Arc`; `rayon` replaces parallel loops; `condition_variable` queues are channels. Never hold a `std::sync::MutexGuard` across `.await`.

## 4. Python semantics that silently change output
```rust
// file: src/pysem.rs
use serde::Serialize;
use serde_json::ser::{Formatter, Serializer};
use std::io;

/// Python `a // b` rounds toward negative infinity. Rust `/` truncates and
/// `div_euclid` differs from Python when `b` is negative.
pub fn floor_div(a: i64, b: i64) -> Option<i64> {
    let (q, r) = (a.checked_div(b)?, a.checked_rem(b)?);
    Some(if r != 0 && (r < 0) != (b < 0) { q - 1 } else { q })
}

/// Python `a % b` takes the sign of `b`.
pub fn modulo(a: i64, b: i64) -> Option<i64> {
    let r = a.checked_rem(b)?;
    Some(if r != 0 && (r < 0) != (b < 0) { r + b } else { r })
}

/// Python `round(x, digits)` for `digits >= 0`: ties go to even on the exact binary value.
pub fn round(x: f64, digits: usize) -> Result<f64, std::num::ParseFloatError> {
    format!("{x:.digits$}").parse()
}

/// Python `s[start:end]`: counts code points, accepts negative indices, never fails.
pub fn slice(s: &str, start: isize, end: isize) -> String {
    let len = s.chars().count() as isize;
    let clamp = |i: isize| if i < 0 { (len + i).max(0) } else { i.min(len) };
    let (a, b) = (clamp(start), clamp(end));
    s.chars().skip(a as usize).take((b - a).max(0) as usize).collect()
}

/// Default `json.dumps`: `", "` and `": "` separators, non-ASCII escaped.
struct PythonJson;

impl Formatter for PythonJson {
    fn begin_array_value<W: ?Sized + io::Write>(&mut self, w: &mut W, first: bool) -> io::Result<()> {
        if first { Ok(()) } else { w.write_all(b", ") }
    }
    fn begin_object_key<W: ?Sized + io::Write>(&mut self, w: &mut W, first: bool) -> io::Result<()> {
        if first { Ok(()) } else { w.write_all(b", ") }
    }
    fn begin_object_value<W: ?Sized + io::Write>(&mut self, w: &mut W) -> io::Result<()> {
        w.write_all(b": ")
    }
    fn write_string_fragment<W: ?Sized + io::Write>(&mut self, w: &mut W, s: &str) -> io::Result<()> {
        for c in s.chars() {
            if c.is_ascii() && c != '\u{7f}' {
                w.write_all(&[c as u8])?;
            } else {
                for unit in c.encode_utf16(&mut [0; 2]) {
                    write!(w, "\\u{unit:04x}")?;
                }
            }
        }
        Ok(())
    }
}

pub fn dumps<T: Serialize>(value: &T) -> serde_json::Result<String> {
    let mut out = Vec::new();
    value.serialize(&mut Serializer::with_formatter(&mut out, PythonJson))?;
    // The formatter only emits ASCII.
    Ok(out.iter().map(|&b| char::from(b)).collect())
}
```
`dumps` needs key order preserved: derive structs in the same field order, or `cargo add serde_json -F preserve_order`. Very large or small floats print differently (`1e+16` in Python, `1e16` here): cover them in fixtures.

Also check:
- `int` is unbounded: use `checked_*` and `num-bigint` if values can exceed `i64`.
- `len(s)` counts code points; `s.len()` counts bytes.
- `sorted` is stable and so is `sort_by`; `sort_unstable` is not.
- `str.split()` is `split_whitespace()`; `split(" ")` keeps empty parts.
- `re` with look-around or backreferences needs `fancy-regex`.
- Truthiness: `if x:` is false for `0`, `""`, `[]` and `None`. Write each condition out.
- Mutable default arguments keep state between calls. If the original relies on it, that is state to port.

## 5. Dynamic typing and exceptions
Find every shape a value takes at run time (read the fixtures), then name them.
```rust
// file: src/dynamic.rs
use serde::Deserialize;

/// `price` arrives as 10, "10" or null.
#[derive(Deserialize)]
#[serde(untagged)]
pub enum Price {
    Number(f64),
    Text(String),
}

#[derive(Debug, thiserror::Error)]
pub enum PriceError {
    // Message copied from the Python `ValueError`: callers may show it.
    #[error("invalid price: '{0}'")]
    Invalid(String),
}

pub fn total(prices: &[Option<Price>]) -> Result<f64, PriceError> {
    prices
        .iter()
        .flatten()
        .map(|p| match p {
            Price::Number(n) => Ok(*n),
            Price::Text(s) => s.trim().parse().map_err(|_| PriceError::Invalid(s.clone())),
        })
        .sum()
}
```
- `except Exception: pass` hides errors on purpose: keep the behavior, add a log line.
- `try/finally` and `with` -> `Drop`.
- A generator -> `impl Iterator`; async generator -> stream or channel.
- `Value` everywhere is Python with extra steps. Use it only for truly open data.

## 6. C++ traps
- Integer conversions: C++ wraps unsigned and truncates casts. `as` does the same silently; `+` panics in debug. Write `wrapping_add` where wrapping is intended, `try_from` elsewhere.
- `char` may be signed; bytes are `u8`, text is `String` only if it is valid UTF-8. Win32 `wchar_t` is UTF-16.
- `unordered_map` iteration order cannot be reproduced. If output depends on it, record what the original prints and agree on an order with the user.
- `std::stoi("12abc")` returns 12; `"12abc".parse::<i32>()` is an error.
- `printf`/`iostream` float formatting (6 significant digits by default) differs from `{}`.
- Undefined behavior in the original (uninitialized read, overflow) has no parity target. Show it to the user.
- Binary file formats: read field by field with explicit endianness. Do not transmute a struct; the C++ layout has padding.

## 7. Porting piece by piece
To keep the app running, call Rust from the old program until the root is ported:
- Python: `pyo3` + `maturin` (same function names and exceptions);
- C++: `cxx` for a typed boundary, or `extern "C"` with `bindgen`/`cbindgen`;
- a Rust panic must not cross into C++: return error codes.

Remove the bridge when the last caller is ported.

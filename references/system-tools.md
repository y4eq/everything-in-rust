# System utilities (task managers, monitors, explorers)

Live data never matches twice, so "same input, same output" needs one extra step.

## 1. Split collect from compute
`collect` calls the OS and returns **raw counters plus a timestamp**. `compute` turns two samples into what the screen shows. Record raw samples once, save them as fixtures and test `compute` exactly.
```rust
/// Share of the whole machine used by one process between two samples, 0 to 100.
/// Times are in the same unit (e.g. 100 ns); `cpus` counts logical processors.
pub fn cpu_percent(busy_before: u64, busy_after: u64, wall: u64, cpus: u32) -> f64 {
    let capacity = wall as f64 * f64::from(cpus);
    if capacity == 0.0 {
        return 0.0;
    }
    (busy_after.saturating_sub(busy_before) as f64 / capacity * 100.0).min(100.0)
}
```
The expected value comes from the original's behavior, not from this formula. If they disagree, the formula is wrong.

## 2. Map every column to its source
Fill this before coding. Starting points for Windows, each to be **confirmed** against the original:

| Value | Candidate source | Trap |
|---|---|---|
| Process list | `NtQuerySystemInformation` or ToolHelp | PIDs are reused: identify by PID + creation time |
| Process CPU | `GetProcessTimes` delta | first sample has no delta |
| Total CPU | PDH `% Processor Utility` or `% Processor Time` | the two differ with turbo and power saving |
| Process memory | private working set | not the same as working set or commit |
| Disk, network | per-process I/O counters, PDH, ETW | I/O counters include more than disk |
| GPU | PDH `GPU Engine` | one instance per process per engine |
| App grouping | top-level windows, parent PID, package identity | parent PID may be dead or reused |

## 3. Compare live
Run both together on the same machine with a controlled load (one busy loop, one large allocation, one big file copy). Sample both several times. Declare the accepted margin per column **before** comparing; names, PIDs, counts and formatting must match exactly.

## 4. Behavior that makes or breaks it
- Refresh interval, and pause while minimized if the original does.
- Sorting, selection, scroll position and expanded groups survive every refresh.
- Access denied on protected processes: show what the original shows; do not crash or hide the row.
- Elevation: same prompts, same features disabled without it.
- Units, rounding, locale separators, column widths, saved layout.
- The monitor's own CPU and memory use, measured against the original (`performance.md`).

Test destructive actions (end task, change priority, disable startup item) only on processes and entries you created for the test.

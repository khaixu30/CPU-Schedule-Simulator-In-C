# Complete Line-by-Line Project Explanation

This document explains **every file and every line of code** in the **CPU Scheduling Simulator** repository, from the root build scripts and the C11 scheduling engine (`core/`) to the Python Tkinter desktop studio (`gui/`).

---

## Table of Contents

1. [System Architecture Overview](#1-system-architecture-overview)
2. [Root Configuration & Build Scripts](#2-root-configuration--build-scripts)
   - [`Makefile`](#makefile-lines-113)
   - [`run.sh`](#runsh-lines-110)
   - [`.gitignore`](#gitignore-lines-121)
3. [C Scheduling Engine (`core/`)](#3-c-scheduling-engine-core)
   - [`core/Makefile`](#coremakefile-lines-126)
   - [`core/include/scheduler.h`](#coreincludeschedulerh-lines-160)
   - [`core/include/algorithms.h`](#coreincludealgorithmsh-lines-145)
   - [`core/include/io.h`](#coreincludeioh-lines-117)
   - [`core/include/cpu_sim.h`](#coreincludecpu_simh-lines-142)
   - [`core/src/main.c`](#coresrcmainc-lines-171)
   - [`core/src/io.c`](#coresrcioc-lines-145)
   - [`core/src/scheduler.c`](#coresrcschedulerc-lines-136)
   - [`core/src/fcfs.c`](#coresrcfcfsc-lines-119)
   - [`core/src/sjf.c`](#coresrcsjfc-lines-181)
   - [`core/src/priority.c`](#coresrcpriorityc-lines-123)
   - [`core/src/srtf.c`](#coresrcsrtfc-lines-168)
   - [`core/src/round_robin.c`](#coresrcround_robinc-lines-1100)
   - [`core/src/cpu_sim.c`](#coresrccpu_simc-lines-1436)
4. [Python Desktop GUI (`gui/`)](#4-python-desktop-gui-gui)
   - [`gui/main.py`](#guimainpy-lines-128)
   - [`gui/simulator/__init__.py`](#guisimulator__init__py-line-1)
   - [`gui/simulator/config.py`](#guisimulatorconfigpy-lines-1196)
   - [`gui/simulator/models.py`](#guisimulatormodelspy-lines-1516)
   - [`gui/simulator/backend.py`](#guisimulatorbackendpy-lines-1309)
   - [`gui/simulator/c_profiler.py`](#guisimulatorc_profilerpy-lines-1672)
   - [`gui/simulator/widgets.py`](#guisimulatorwidgetspy-lines-1265)
   - [`gui/simulator/code_editor.py`](#guisimulatorcode_editorpy-lines-1265)
   - [`gui/simulator/debug_console.py`](#guisimulatordebug_consolepy-lines-1155)
   - [`gui/simulator/charts.py`](#guisimulatorchartspy-lines-1833)
   - [`gui/simulator/main_window.py`](#guisimulatormain_windowpy-lines-11822)

---

## 1. System Architecture Overview

1. **Native C11 Engine (`core/build/scheduler`)**: Implements FCFS, SJF, Priority, SRTF, and Round Robin in both single-burst mode and tick-by-tick multi-burst simulation (`--cpu-sim`) with I/O blocking and context-switch overhead.
2. **Linux C Profiler (`gui/simulator/c_profiler.py`)**: Compiles user-supplied C code via `gcc`, inspects x86-64 machine instructions via `objdump -d -M intel`, and records real CPU/I/O bursts and `fork()` process trees via `strace -ff -ttt -T`.
3. **Subprocess Bridge (`gui/simulator/backend.py`)**: Formats process workloads into plain-text `stdin`, spawns `core/build/scheduler`, and parses `PROC`, `SUMMARY`, and `TRACE` lines into typed Python dataclasses.
4. **Tkinter Studio (`gui/simulator/main_window.py`, `widgets.py`, `charts.py`, `code_editor.py`)**: Provides a rounded, dual-theme desktop interface with persistent workspace state, interactive Gantt & comparison charts, a tick-by-tick CPU Core Lab, and a live log viewer.

---

## 2. Root Configuration & Build Scripts

### `Makefile` (Lines 1–13)

- **L1**: `.PHONY: all build run clean` — Declares phony targets so `make` always runs them regardless of whether files with those names exist.
- **L2**: Blank separator line.
- **L3–L4**: `all: build` — Sets the default target (`make`) to run `build`.
- **L5**: Blank separator line.
- **L6–L7**: `build:` invokes `$(MAKE) -C core` to compile the C engine inside `core/`.
- **L8**: Blank separator line.
- **L9–L10**: `run: build` ensures the C binary is built, then launches `python3 gui/main.py`.
- **L11**: Blank separator line.
- **L12–L13**: `clean:` runs `make clean` inside `core/` and removes Python `__pycache__` folders and runtime `logs/`.

### `run.sh` (Lines 1–10)

- **L1**: `#!/usr/bin/env bash` — Uses the system `bash` found on `$PATH`.
- **L2**: `set -euo pipefail` — Exits immediately on command errors, unset variables, or failed pipeline stages.
- **L3**: Blank separator line.
- **L4**: `ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"` — Resolves the absolute path of the repository root regardless of where the script is invoked from.
- **L5**: Blank separator line.
- **L6–L7**: Prints status message and builds the C scheduling engine with `make -C "$ROOT_DIR/core"`.
- **L8**: Blank separator line.
- **L9–L10**: Prints launch message and `exec`s `python3 "$ROOT_DIR/gui/main.py" "$@"` (replacing the shell process with the Python GUI and forwarding CLI arguments).

### `.gitignore` (Lines 1–21)

- **L1–L5**: Ignores compiled C build directory (`core/build/`), object files (`*.o`), Windows executables (`*.exe`), and generic binaries (`*.out`).
- **L6–L12**: Ignores Python bytecode caches (`__pycache__/`, `*.py[cod]`, `*$py.class`) and virtual environment folders (`.venv/`, `venv/`).
- **L13–L15**: Ignores runtime `logs/` directory and `*.log` files.
- **L16–L21**: Ignores editor/OS metadata folders (`.vscode/`, `.idea/`, `.DS_Store`).

---

## 3. C Scheduling Engine (`core/`)

### `core/Makefile` (Lines 1–26)

- **L1**: `CC := gcc` — Selects the GCC C compiler.
- **L2**: `CFLAGS := -Wall -Wextra -std=c11 -O2 -Iinclude` — Enables strict warnings, C11 standard, O2 optimization, and header search path `core/include/`.
- **L3**: `TARGET := build/scheduler` — Output binary path.
- **L4**: Blank separator line.
- **L5**: `SRCS := ...` — Lists all 9 C source files (`main.c`, `io.c`, `scheduler.c`, `fcfs.c`, `sjf.c`, `priority.c`, `srtf.c`, `round_robin.c`, `cpu_sim.c`).
- **L6**: `OBJS := $(patsubst src/%.c,build/obj/%.o,$(SRCS))` — Maps each `src/*.c` path to `build/obj/*.o`.
- **L7**: `HDRS := ...` — Lists all 4 header files so editing any header triggers recompilation.
- **L8**: Blank separator line.
- **L9**: `.PHONY: all clean` — Marks `all` and `clean` as phony targets.
- **L10**: Blank separator line.
- **L11**: `all: $(TARGET)` — Default target builds `build/scheduler`.
- **L12**: Blank separator line.
- **L13–L14**: Links all `$(OBJS)` into `build/scheduler`, ensuring `build` directory exists via order-only prerequisite `| build`.
- **L15**: Blank separator line.
- **L16–L17**: Pattern rule compiling each `src/%.c` into `build/obj/%.o`, depending on headers and `| build/obj`.
- **L18**: Blank separator line.
- **L19–L23**: Creates `build` and `build/obj` directories with `mkdir -p`.
- **L24**: Blank separator line.
- **L25–L26**: `clean:` removes `build/` and all compiled artifacts.

### `core/include/scheduler.h` (Lines 1–60)

- **L1–L2**: `#ifndef SCHEDULER_H` / `#define SCHEDULER_H` — Include guard preventing multiple inclusion.
- **L3–L4**: `#include <stdint.h>` — Imports fixed-width integer types (`int32_t`).
- **L5–L7**: Comment and `#define MAX_PROC 20` — Caps maximum simultaneous processes at 20 (synchronized with `MAX_PROC` in Python).
- **L8–L18**: `AlgorithmType` enum mapping numeric flags `1..5` (`ALGO_FCFS=1`, `ALGO_SJF=2`, `ALGO_PRIORITY=3`, `ALGO_SRTF=4`, `ALGO_ROUND_ROBIN=5`) sent over stdin.
- **L19–L32**: `Process` struct holding `pid`, `arrival`, `burst`, `priority`, `completion`, `turnaround`, `waiting`, and `remaining` (all `int32_t`).
- **L33–L37**: `ProcessCompareFn` typedef for a comparator function pointer taking two `const Process *` pointers and returning `int`.
- **L38–L42**: Prototype for `swap_process(Process *a, Process *b)`.
- **L43–L47**: Prototype for `sort_processes(Process procs[], int32_t n_proc, ProcessCompareFn cmp)`.
- **L48–L53**: Prototype for `simulate_ordered(Process procs[], int32_t n_proc)`.
- **L54–L59**: Prototype for `compute_stats(Process procs[], int32_t n_proc)`.
- **L60**: `#endif /* SCHEDULER_H */` — Closes include guard.

### `core/include/algorithms.h` (Lines 1–45)

- **L1–L2**: Include guard `ALGORITHMS_H`.
- **L3–L4**: `#include "scheduler.h"` — Brings in `Process` and `int32_t`.
- **L5–L11**: Docstring and prototype for `run_fcfs(Process procs[], int32_t n_proc)`.
- **L12–L18**: Docstring and prototype for `run_sjf(Process procs[], int32_t n_proc)`.
- **L19–L25**: Docstring and prototype for `run_priority(Process procs[], int32_t n_proc)`.
- **L26–L33**: Docstring and prototype for `run_srtf(Process procs[], int32_t n_proc)`.
- **L34–L43**: Docstring and prototype for `run_round_robin(Process procs[], int32_t n_proc, int32_t quantum)`.
- **L44–L45**: Closes `ALGORITHMS_H` include guard.

### `core/include/io.h` (Lines 1–17)

- **L1–L2**: Include guard `IO_H`.
- **L3–L4**: `#include "scheduler.h"` — Provides `Process` and `int32_t`.
- **L5–L10**: Docstring and prototype for `io_read_int_line(void)` (reads one decimal integer line from `stdin`).
- **L11–L16**: Docstring and prototype for `io_print_results(const Process procs[], int32_t n_proc)` (prints `<pid> <ct> <tat> <wt>` and `DONE`).
- **L17**: Closes `IO_H` include guard.

### `core/include/cpu_sim.h` (Lines 1–42)

- **L1–L2**: Include guard `CPU_SIM_H`.
- **L3–L5**: Includes `<stdint.h>` and `"scheduler.h"`.
- **L6–L8**: `#define MAX_BURSTS 32` (max alternating CPU/I/O bursts per process) and `#define MAX_SIM_TICKS 5000` (simulation tick cap to guard against runaway inputs).
- **L9–L34**: `SimBurstProcess` struct storing static attributes (`pid`, `arrival`, `priority`, `n_bursts`, `bursts[MAX_BURSTS]`), runtime state (`burst_idx`, `rem_in_burst`, `state`), and computed metrics (`first_run`, `completion`, `turnaround`, `waiting`, `response`, `total_cpu`, `total_io`).
- **L35–L40**: Docstring and prototype for `cpu_sim_main(void)`.
- **L41–L42**: Closes `CPU_SIM_H` include guard.

---
### `core/src/main.c` (Lines 1–71)

- **L1–L3**: Standard C headers `<stdio.h>`, `<stdlib.h>`, `<string.h>`.
- **L4–L8**: Local project headers `"algorithms.h"`, `"cpu_sim.h"`, `"io.h"`, `"scheduler.h"`.
- **L9–L11**: Comment and `#define DEFAULT_QUANTUM 2` fallback time slice for Round Robin.
- **L12–L16**: `main(int argc, char *argv[])` — If `"--cpu-sim"` is passed as `argv[1]`, delegates immediately to `cpu_sim_main()`.
- **L17–L21**: Zero-initializes `Process procs[MAX_PROC]`, reads `algo` and `n_proc` via `io_read_int_line()`, and sets `quantum = DEFAULT_QUANTUM`.
- **L22–L27**: Validates `n_proc <= MAX_PROC`; prints error to `stderr` and exits with `EXIT_FAILURE` if exceeded.
- **L28–L31**: Clamps negative `n_proc` to `0`.
- **L32–L38**: Loops `i` from `0` to `n_proc - 1`, reading `pid`, `arrival`, `burst`, and `priority` for each process.
- **L39–L46**: For `ALGO_ROUND_ROBIN`, reads one additional line for `quantum` and falls back to `DEFAULT_QUANTUM` if `<= 0`.
- **L47–L65**: `switch (algo)` dispatches to `run_sjf`, `run_priority`, `run_srtf`, `run_round_robin`, or defaults to `run_fcfs`.
- **L66–L68**: Computes `turnaround` and `waiting` via `compute_stats()` and prints results via `io_print_results()`.
- **L69–L71**: Returns `EXIT_SUCCESS`.

### `core/src/io.c` (Lines 1–45)

- **L1–L5**: Includes `"io.h"` and `<stdio.h>`; defines `LINE_BUF_SIZE 32`.
- **L6–L23**: `io_read_int_line()` reads characters from `stdin` until `\n` or `EOF`, skipping `\r` (CRLF safe) and storing up to `LINE_BUF_SIZE - 2` characters, then null-terminates `buf`.
- **L24–L33**: Iterates over `buf`, converting ASCII digits `'0'..'9'` into a base-10 `int32_t value` and returning it.
- **L34–L45**: `io_print_results()` prints each process's `pid completion turnaround waiting` line, prints `DONE`, and calls `fflush(stdout)`.

### `core/src/scheduler.c` (Lines 1–36)

- **L1–L2**: Includes `"scheduler.h"`.
- **L3–L7**: `swap_process(a, b)` exchanges two `Process` structs via a temporary `Process tmp`.
- **L8–L17**: `sort_processes(procs, n_proc, cmp)` performs a stable bubble sort using `cmp(&procs[i], &procs[i + 1]) > 0`.
- **L18–L29**: `simulate_ordered(procs, n_proc)` advances `current_time` across pre-sorted processes (jumping forward on CPU idle if `current_time < procs[i].arrival`), adds `burst`, and records `completion`.
- **L30–L36**: `compute_stats(procs, n_proc)` calculates `turnaround = completion - arrival` and `waiting = turnaround - burst`.

### `core/src/fcfs.c` (Lines 1–19)

- **L1–L5**: Includes `"algorithms.h"` and documents FCFS ordering.
- **L6–L14**: `compare_fcfs(a, b)` sorts by `arrival` ascending, breaking ties by `priority` ascending, returning `0` on full tie (preserving input order).
- **L15–L19**: `run_fcfs(procs, n_proc)` calls `sort_processes(..., compare_fcfs)` then `simulate_ordered()`.

### `core/src/sjf.c` (Lines 1–81)

- **L1–L5**: Includes `"algorithms.h"`, `<limits.h>`, `<stdbool.h>`, `<stddef.h>`.
- **L6–L25**: `is_better_sjf_candidate(cand, best, best_burst)` compares candidate `cand` against current `best`: prefers shorter `burst`, then lower `priority`, then lower `pid`.
- **L26–L39**: `find_next_arrival(procs, n_proc)` scans incomplete processes (`remaining != 0`) to find the minimum `arrival` time when the CPU is idle.
- **L40–L44**: `run_sjf()` initializes `remaining = burst` for each process.
- **L45–L51**: Sets `current_time = 0`, `completed = 0`, and enters main loop while `completed < n_proc`.
- **L52–L62**: Scans all arrived incomplete processes (`remaining != 0 && arrival <= current_time`) and selects `best_idx` using `is_better_sjf_candidate()`.
- **L63–L71**: If no process has arrived yet (`best_idx == -1`), jumps `current_time` to `find_next_arrival()` (or breaks if `INT32_MAX`).
- **L72–L81**: Advances `current_time` to at least `arrival`, adds `burst`, sets `completion`, marks `remaining = 0`, and increments `completed`.

### `core/src/priority.c` (Lines 1–23)

- **L1–L6**: Includes `"algorithms.h"` and documents priority comparator.
- **L7–L18**: `compare_priority(a, b)` orders by `priority` ascending (lower = higher priority), tie-breaking by `arrival` ascending then `pid` ascending.
- **L19–L23**: `run_priority(procs, n_proc)` sorts using `compare_priority` and runs `simulate_ordered()`.

### `core/src/srtf.c` (Lines 1–68)

- **L1–L12**: Includes `"algorithms.h"` and defines `srtf_better(a, b)` comparing `remaining`, then `priority`, then `pid`.
- **L13–L20**: `run_srtf()` declares loop variables and returns early if `n_proc <= 0`.
- **L21–L31**: Initializes `remaining = burst` and `completion = 0`; zero-burst processes finish immediately at `arrival`.
- **L32–L43**: Main tick loop (`while (done < n_proc)`): finds arrived incomplete process with smallest remaining time via `srtf_better()`.
- **L44–L57**: If no process is ready (`best < 0`), jumps `time` to the earliest arrival among remaining processes.
- **L58–L68**: Runs the chosen process for 1 tick (`remaining--`, `time++`) allowing preemption on the next tick, and records `completion = time` when `remaining == 0`.

### `core/src/round_robin.c` (Lines 1–100)

- **L1–L4**: Includes `"algorithms.h"` and sets `RR_QUEUE_CAP = MAX_PROC + 1` for the circular queue.
- **L5–L15**: `rr_arrives_before(a, b)` orders initial admission by `arrival`, then `priority`, then `pid`.
- **L16–L29**: `run_round_robin()` allocates `order[]`, circular `queue[]`, `head`, `tail`, `count`, clamps `n_proc <= MAX_PROC`, and clamps `quantum <= 0` to `1`.
- **L30–L49**: Initializes `remaining` and `completion`, handles zero-burst jobs, and insertion-sorts `order[]` stably using `rr_arrives_before()`.
- **L50–L62**: At each step, admits all processes whose `arrival <= time` into the circular queue.
- **L63–L70**: If `count == 0`, advances `time` to the next un-admitted arrival.
- **L71–L79**: Dequeues `cur` from `head`, executes `run = min(remaining, quantum)` ticks, decrements `remaining`, and advances `time += run`.
- **L80–L89**: Admits any newly arrived processes (`arrival <= time`) **before** re-queueing the preempted process.
- **L90–L100**: Marks `completion = time` and increments `done` if `remaining == 0`, otherwise appends `cur` back to `tail`.

### `core/src/cpu_sim.c` (Lines 1–436)

- **L1–L13**: Includes `"cpu_sim.h"`, `<stdbool.h>`, `<stdio.h>`, `<stdlib.h>`, and defines state enum `PROC_NEW=0`, `PROC_READY=1`, `PROC_RUNNING=2`, `PROC_BLOCKED=3`, `PROC_DONE=4`.
- **L14–L26**: `compare_admit_order(a, b)` sorts simultaneous arrivals/I/O unblocks deterministically by `arrival`, `priority`, `pid`.
- **L27–L36**: `is_better_sjf_or_srtf(cand, best)` compares `rem_in_burst`, `priority`, `pid`.
- **L37–L46**: `is_better_priority(cand, best)` compares `priority`, `arrival`, `pid`.
- **L47–L53**: `remove_ready_at(ready_q, &ready_len, pos)` shifts array elements left to remove index `pos` from `ready_q`.
- **L54–L66**: `print_pid_csv()` prints `"-"` when empty or comma-separated PIDs for `TRACE` output.
- **L67–L95**: `pick_from_ready(algo, procs, ready_q, ready_len)` returns `0` (FIFO head) for FCFS/RR, or scans `ready_q` using `is_better_priority` (Priority) or `is_better_sjf_or_srtf` (SJF/SRTF).
- **L96–L115**: `cpu_sim_main()` reads `<algo> <n_proc> <quantum> <cs_cost>` from `stdin` and validates bounds.
- **L116–L148**: Reads each process's `<pid> <arrival> <priority> <n_bursts>` and its alternating CPU/I/O burst durations, accumulating `total_cpu` (even indices) and `total_io` (odd indices), and initializing `state = PROC_NEW`, `first_run = -1`.
- **L149–L167**: Initializes `ready_q`, `unblocked_flag`, `running_idx`, `pending_idx`, `cs_rem`, `quantum_rem`, `rr_preempt_idx`, `last_cpu_pid`, and tick counters.
- **L168–L182**: Skips any leading zero-duration bursts and marks completely zero-length processes as `PROC_DONE` immediately.
- **L183–L196**: Defines `TraceRec` and heap-allocates `traces` array (`MAX_SIM_TICKS` entries) so `PROC` and `SUMMARY` print before `TRACE` lines.
- **L197–L226**: Main simulation tick loop (`while (done_count < n_proc && tick < MAX_SIM_TICKS)`): collects `PROC_NEW` arrivals (`arrival <= tick`) and `unblocked_flag` tasks into `batch[]`, sorts them with `compare_admit_order`, and appends them to `ready_q`.
- **L227–L233**: Re-queues any Round Robin task preempted at the end of the previous tick **after** new arrivals for the current tick.
- **L234–L244**: Snapshots all processes in `PROC_BLOCKED` at the start of the tick into `was_blocked[]` and `blocked_list[]`.
- **L245–L273**: For `ALGO_SRTF`, checks if a newly ready process has strictly better remaining burst than `running_idx`; if so, preempts `running_idx` back to `ready_q`, increments `context_switches` if `last_cpu_pid` changes, and enters context-switch delay (`cs_rem = cs_cost`) or dispatches directly.
- **L274–L293**: If CPU is idle (`running_idx == -1`) and not mid-context-switch (`cs_rem == 0`) and `ready_len > 0`, picks next process via `pick_from_ready()`, counts context switch if switching away from a different `last_cpu_pid`, and starts CS delay or dispatches immediately.
- **L294–L314**: Records `TraceRec` snapshot for the current tick (`RUN`, `CS`, or `IDLE`, active PID, ready queue, blocked list).
- **L315–L324**: If `cs_rem > 0`, consumes 1 `cs_ticks`; when `cs_rem` hits `0`, promotes `pending_idx` to `PROC_RUNNING`.
- **L325–L363**: Otherwise if `running_idx >= 0`, sets `first_run` if unset, updates `last_cpu_pid`, decrements `rem_in_burst` and `quantum_rem`, increments `busy_ticks`; on burst completion advances `burst_idx` to either `PROC_DONE`, `PROC_BLOCKED` (I/O burst), or next CPU burst; handles RR quantum expiry by setting `rr_preempt_idx`; if CPU has no task, increments `idle_ticks`.
- **L364–L387**: Advances I/O timers by 1 tick for every process in `was_blocked[]`; on I/O completion either finishes (`PROC_DONE`), enters another I/O burst, or sets `unblocked_flag[i] = 1` for admission on the next tick.
- **L388–L390**: Increments `tick` and closes the simulation loop.
- **L391–L414**: Computes final `turnaround`, `waiting`, `response` for each process and prints `PROC <pid> <ct> <tat> <wt> <rt> <cpu> <io>`.
- **L415–L418**: Computes `util_x100 = (busy_ticks * 10000LL) / makespan` and prints `SUMMARY`.
- **L419–L435**: Prints all `TRACE` records, frees `traces`, prints `DONE`, flushes `stdout`, and returns `EXIT_SUCCESS`.

---
## 4. Python Desktop GUI (`gui/`)

### `gui/main.py` (Lines 1–28)

- **L1–L4**: Module docstring and imports (`os`, `sys`).
- **L5–L8**: Resolves `GUI_DIR` and inserts it into `sys.path` if not already present so `simulator.*` imports work regardless of the caller's working directory.
- **L9–L11**: Imports `C_EXE`, `_GUI_DIR`, `ROOT_DIR`, `log` from `simulator.config`, and `SchedulerApp` from `simulator.main_window`.
- **L12–L23**: `main()` logs Python version, platform, directory paths, C binary path, and whether the binary exists, then creates `SchedulerApp()` and starts `app.mainloop()`.
- **L24–L28**: Standard `if __name__ == "__main__": main()` entry guard.

### `gui/simulator/__init__.py` (Line 1)

- **L1**: Package docstring marking `gui/simulator` as a Python package.

### `gui/simulator/config.py` (Lines 1–196)

- **L1–L9**: Module docstring and imports (`logging`, `os`, `sys`, `tkinter`, `tkfont`, typing helpers).
- **L10–L25**: Resolves repository paths (`PACKAGE_DIR`, `GUI_DIR`, `ROOT_DIR`, `CORE_DIR`, `EXE_NAME`, `C_EXE` pointing to `core/build/scheduler`, `LOG_DIR` creating `logs/`, `LOG_FILE`), and defines `MAX_PROC = 20` and `DEFAULT_QUANTUM = 2`.
- **L26–L39**: Configures Python `logging` to write `DEBUG` telemetry to `logs/scheduler_debug.log` (overwriting on each session) and defines `log_sep(title)` for visual log section headers.
- **L40–L83**: `DARK_THEME` dictionary defining calm slate-navy backgrounds (`BG`, `BG_ALT`, `CARD`, `SURFACE`, `SURFACE_HOVER`), borders, text hierarchy, accent colors (`ACCENT`, `GREEN`, `AMBER`, `RED`, `INDIGO`), chart fills, and C syntax highlighting colors.
- **L84–L127**: `LIGHT_THEME` dictionary defining high-contrast light alabaster/white backgrounds and corresponding text, accent, chart, and syntax colors.
- **L128–L165**: Algorithm metadata tables: `ALGO_COLORS` (chart color per algorithm), `ALGO_FLAGS` (`"1"`–`"5"` stdin flags), `ALGO_ORDER` (`["FCFS", "SJF", "PRIORITY", "SRTF", "RR"]`), `ALGO_SHORT`, `ALGO_FULL`, and `GANTT_PALETTE` (10 distinct process colors).
- **L166–L196**: `resolve_fonts(root)` queries `tkfont.families(root)` and selects the best installed sans-serif (`IBM Plex Sans`, `Adwaita Sans`, `Noto Sans`, `DejaVu Sans`, etc.) and monospace (`JetBrains Mono`, `IBM Plex Mono`, `Adwaita Mono`, `Hack`, etc.) font families with safe Tk fallbacks.

### `gui/simulator/models.py` (Lines 1–516)

- **L1–L8**: Module docstring, imports (`deque`, `dataclass`, `field`, typing), and `Timeline` type alias.
- **L9–L21**: `Process` dataclass storing single-burst metrics (`pid`, `arrival`, `burst`, `priority`, `completion`, `turnaround`, `waiting`).
- **L22–L43**: `BurstProcess` dataclass storing multi-burst CPU/I/O sequences (`bursts`), real Linux timing metrics (`real_cpu_ms`, `real_io_ms`, `real_wall_ms`, `instruction_count`, `syscall_count`), and simulation results (`completion`, `turnaround`, `waiting`, `response`, `total_cpu`, `total_io`).
- **L44–L54**: `CpuTick` dataclass representing a single clock tick snapshot (`tick`, `state`, `running_pid`, `ready_pids`, `blocked_pids`).
- **L55–L74**: `CpuSimResult` dataclass holding aggregate algorithm results (`makespan`, `busy_ticks`, `idle_ticks`, `cs_ticks`, `context_switches`, `cpu_util`, `throughput`, `avg_tat`, `avg_wt`, `avg_rt`, merged `timeline`, and per-tick `ticks`).
- **L75–L91**: `InstructionMix` dataclass counting static x86-64 instructions (`alu`, `memory`, `branch`, `call_sys`, `other`), user `functions`, `asm_lines`, and a `total` property.
- **L92–L109**: `CProfileReport` dataclass bundling `processes`, `tick_scale_ms`, `compile_ms`, `binary_size`, `wall_ms`, `stdout_text`, `stderr_text`, `compiler_output`, `inst_mix`, `used_fork`, `raw_process_cnt`, and `notes`.
- **L110–L122**: `build_segments_from_ticks(ticks)` merges consecutive `CpuTick` entries with identical `(running_pid, state)` into `(pid, start, end, state)` segments for Gantt rendering.
- **L123–L130**: `_append_segment()` appends or merges contiguous `(pid, start, end)` intervals.
- **L131–L156**: `_build_srtf(procs)` simulates 1-tick preemptive SRTF intervals mirroring `core/src/srtf.c`.
- **L157–L200**: `_build_round_robin(procs, quantum)` simulates Round Robin intervals mirroring `core/src/round_robin.c`.
- **L201–L256**: `build_timeline(algo, procs, quantum)` dispatches to `_build_srtf`, `_build_round_robin`, or builds non-preemptive intervals for `SJF`, `PRIORITY`, and `FCFS`.
- **L257–L450**: `C_PRESETS` dictionary containing 4 built-in C programs: `"Convoy Effect (fork)"` (prime-counting child processes), `"CPU vs I/O Mix (fork)"` (ALU loops interleaved with `usleep()` I/O waits), `"Matrix & Sort (fork)"` (matrix multiply, insertion sort, Fibonacci), and `"Single C Program"` (single-process checksum + `usleep`).
- **L451–L516**: `MULTI_C_PRESETS` list of `(filename, arrival, priority, source_code)` tuples for 4 independent C tasks (`prime_sieve.c`, `io_sensor.c`, `bubble_sort.c`, `quick_hash.c`).

### `gui/simulator/backend.py` (Lines 1–309)

- **L1–L24**: Module docstring, imports (`os`, `subprocess`, typing), and imports from `.config` and `.models`.
- **L25–L41**: `_ensure_binary()` verifies that `core/build/scheduler` exists and has execute (`os.X_OK`) permission, raising clear `FileNotFoundError` or `PermissionError` instructions if missing.
- **L42–L119**: `run_c_scheduler(algo, procs, quantum)` validates `len(procs) <= MAX_PROC`, checks the binary, formats stdin lines (`algo_flag`, `n_proc`, per-process `pid/arrival/burst/priority`, optional `quantum`), runs `C_EXE` with a 10 s timeout, logs stdout/stderr, checks return code, and parses output via `_parse_output()`.
- **L120–L166**: `_parse_output(stdout, procs)` parses `<pid> <completion> <turnaround> <waiting>` lines until `DONE` and returns populated `Process` objects.
- **L167–L214**: `run_cpu_sim(algo, procs, quantum, cs_cost)` builds the multi-burst stdin payload (`<algo_flag> <n_proc> <quantum> <cs_cost>` followed by `<pid> <arrival> <priority> <n_bursts> <bursts...>`) and invokes `[C_EXE, "--cpu-sim"]` with a 10 s timeout.
- **L215–L309**: `_parse_cpu_sim_output(algo, stdout, base_procs)` parses `PROC`, `SUMMARY`, and `TRACE` lines into `BurstProcess` and `CpuTick` lists, computes averages (`avg_tat`, `avg_wt`, `avg_rt`, `throughput`), builds merged Gantt `timeline` segments, and returns `CpuSimResult`.

### `gui/simulator/c_profiler.py` (Lines 1–672)

- **L1–L18**: Module docstring, imports (`os`, `re`, `shutil`, `subprocess`, `tempfile`, `time`, `dataclass`), local imports, and `CompileError` exception class.
- **L19–L61**: Compiled regexes for `objdump` disassembly (`_FUNC_HDR_RE`, `_INSN_RE`), CRT boilerplate filter (`_CRT_FUNCS`), x86-64 mnemonic classification sets (`_ALU_MNEM`, `_MEM_MNEM`, `_BRANCH_MNEM`, `_CALL_MNEM`), and `strace` line parsers (`_TRAIL_DUR_RE`, `_SYSCALL_RE`, `_UNFINISHED_RE`, `_RESUMED_RE`, `_SIGCHLD_RE`).
- **L62–L74**: `_RawTraceProc` internal dataclass holding raw microsecond bursts and syscall counts per traced OS PID.
- **L75–L106**: `compile_c_source(source_code, work_dir, name, opt_level)` writes `source_code` to disk, compiles with `gcc <opt> -Wall -Wextra -pthread ... -lm`, times compilation in milliseconds, raises `CompileError` on failure, and returns `(bin_path, compile_ms, size, diag)`.
- **L107–L171**: `analyze_binary_disassembly(binary_path)` runs `objdump -d -M intel`, filters out CRT/PLT boilerplate functions, counts instructions into `alu`/`memory`/`branch`/`call_sys`/`other`, and captures up to 220 formatted assembly lines.
- **L172–L356**: `_parse_strace_dir(trace_prefix, base_name)` discovers all per-PID `strace -ff` trace files, parses syscalls (including `<unfinished ...>` / `<... resumed>` pairs, `clone` child spawn timestamps, `setpriority`, `SIGCHLD` CPU times, and `[Tag]` labels), converts inter-syscall gaps into `"CPU"` bursts and `nanosleep`/`clock_nanosleep`/blocking `write`/`read` durations into `"IO"` bursts, skips pure spawner-only parent processes when `fork()` children exist, and ensures every process has at least one CPU burst.
- **L357–L372**: `_run_without_strace(binary_path, base_name)` executes the compiled binary directly and wraps wall-clock execution time as a single `"CPU"` burst when `strace` is not installed.
- **L373–L386**: `_choose_tick_scale_us(raw_procs, requested_ms)` selects either the user-requested tick duration or an automatic microsecond-per-tick scale from nice round steps (`100 us`–`50 ms`) so timelines stay within ~28 ticks for readability.
- **L387–L457**: `_quantize_raw_procs(...)` shifts arrival times relative to the earliest process, applies optional arrival/priority overrides (used in Multi-C mode), drops negligible I/O noise (`< 0.35` ticks), folds adjacent same-type bursts, quantizes microsecond durations to integer ticks (`>= 1`), caps bursts at 32, and builds `BurstProcess` objects.
- **L458–L528**: `profile_c_program(source_code, opt_level, tick_scale_ms, name)` orchestrates temporary workspace creation, compilation, `objdump` disassembly, `strace -ff -ttt -T` execution, burst quantization, and single-process advisory notes, returning `CProfileReport`.
- **L529–L672**: `profile_multi_c_programs(programs, opt_level, tick_scale_ms)` compiles, disassembles, and `strace`-profiles up to `MAX_PROC` independent C programs in isolated subdirectories, aggregates instruction mixes, merges each program's bursts with its configured arrival tick and priority, and returns a unified `CProfileReport`.

---
### `gui/simulator/widgets.py` (Lines 1–265)

- **L1–L5**: Module docstring and imports (`tkinter`, `tkfont`, typing).
- **L6–L47**: `draw_rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs)` draws a smooth rounded rectangle on any `tk.Canvas` using a 20-point B-spline polygon (`smooth=True, splinesteps=24`) with duplicated edge endpoints so straight sides remain flat while corners curve cleanly; falls back to `create_rectangle` for tiny sizes or `radius <= 1`.
- **L48–L135**: `RoundedCard(tk.Canvas)` provides a rounded elevated card container:
  - **L51–L80**: `__init__` configures outer canvas background, creates interior `self.body` frame via `create_window`, binds `<Configure>` to `_on_canvas_configure`, and optionally binds `body` `<Configure>` when `auto_height=True`.
  - **L81–L86**: `_on_body_configure` dynamically resizes the card's requested height to `body.winfo_reqheight() + 2 * pad_y`.
  - **L87–L106**: `_on_canvas_configure` redraws the rounded border/fill (`tags="card_bg"`), lowers it behind `self.body`, and updates the embedded frame window width/height.
  - **L107–L135**: `set_colors(...)` updates outer, card, and border colors in-place.
- **L136–L265**: `RoundedButton(tk.Canvas)` implements a pill/rounded button with hover feedback and in-place styling:
  - **L139–L184**: `__init__` measures label text width/height via `tkfont.Font`, sizes the canvas, draws initial state, and binds `<Enter>`, `<Leave>`, `<Button-1>`, `<ButtonRelease-1>`, and `<Configure>`.
  - **L185–L211**: `_on_configure` and `_draw` clear and redraw the rounded pill and centered text using hover or normal fill.
  - **L212–L228**: Hover and click-release handlers (`_on_enter`, `_on_leave`, `_on_press`, `_on_release`) verify the pointer is inside the widget and invoke `command` when enabled.
  - **L229–L265**: `set_text()`, `set_colors()`, and `set_enabled()` update label text, dimensions, colors, and cursor in-place without destroying the widget.

### `gui/simulator/code_editor.py` (Lines 1–265)

- **L1–L8**: Module docstring, imports (`re`, `tkinter`), and `DARK_THEME` import.
- **L9–L29**: Defines C keywords (`_C_KEYWORDS`), C primitive/POSIX types (`_C_TYPES`), and compiled regexes for keywords (`_KW_RE`), types (`_TYPE_RE`), preprocessor directives (`_PP_RE`), numeric literals (`_NUM_RE`), string/char literals (`_STR_RE`), function calls (`_FN_RE`), and single/multi-line comments (`_LINE_CMT_RE`, `_BLK_CMT_RE`).
- **L30–L114**: `CCodeEditor(tk.Frame)` sets `FONT_SIZE = 11`, builds a synchronized read-only line-number `_gutter`, vertical and horizontal scrollbars (`_vsb`, `_hsb`), and editable `_text` widget with `undo=True`, configures syntax tags, and binds key, modified, Tab, Enter, and scroll-wheel events.
- **L115–L147**: `_configure_tags()` and `apply_theme()` style syntax tags (`KW`, `TYPE`, `PP`, `FN`, `NUM`, `STR`, `CMT`) with tag priority (`tag_raise` so comments override strings/keywords) and refresh editor colors.
- **L148–L171**: `get_code()` returns editor text (`"1.0"` to `"end-1c"`); `set_code(code)` cancels any pending `_hl_job`, suppresses `<<Modified>>` while replacing text, resets undo history (`edit_reset()`), resets scroll to top-left (`moveto(0.0)`), updates line numbers, and highlights immediately.
- **L172–L211**: Scroll synchronization (`_on_vsb`, `_on_text_yscroll`, `_sync_gutter_scroll`, `_align_gutter_idle`, `_forward_wheel_to_text`), 4-space `_on_tab`, and brace-aware auto-indent `_on_return`.
- **L212–L240**: `_on_modified()`, `_schedule_update()` (debounces highlighting by 120 ms), and `_update_gutter()` (generates `1..N` line numbers and adjusts gutter width).
- **L241–L265**: `_highlight()` clears existing tags and applies regex matches to character offset spans (`1.0+{s}c` to `1.0+{e}c`).

### `gui/simulator/debug_console.py` (Lines 1–155)

- **L1–L9**: Module docstring, imports (`os`, `tkinter`), `DARK_THEME`, `LOG_FILE`, and rounded widgets.
- **L10–L100**: `DebugConsole(tk.Toplevel)` creates a floating `920x520` log viewer window with a rounded top toolbar (`Log file:` label, `Refresh` button, `Clear` button), a rounded editor card holding a scrollable `tk.Text`, color tags (`ERROR`, `WARNING`, `DEBUG`, `SEP`, `STDIN`, `STDOUT`), initial load, and polling start.
- **L101–L108**: `_clear()` clears the text widget, truncates `LOG_FILE`, and resets `_last_size`.
- **L109–L146**: `_refresh()` reads `LOG_FILE` only when its length changes, classifies each line by tag, inserts it, and auto-scrolls to the end.
- **L147–L155**: `_poll()` re-runs `_refresh()` every 800 ms while the window exists.

### `gui/simulator/charts.py` (Lines 1–833)

- **L1–L14**: Module docstring, imports, and `_clear_children(parent)` helper destroying child widgets before redrawing.
- **L15–L32**: `_nice_ceil(value)` rounds axis maxima up to clean steps (`1.0`–`10.0` scaled by powers of 10); `_format_tick(val, is_float)` formats axis labels cleanly without trailing `.0`.
- **L33–L66**: `_create_responsive_canvas(parent, bg_color, renderer, height)` mounts a `tk.Canvas`, tracks `last_size`, binds `<Configure>`, and schedules an `after_idle` initial draw so charts never appear blank.
- **L67–L90**: `draw_placeholder(parent, ui_font, theme, message, height)` renders a rounded CPU badge and calm guidance message when no simulation has run yet.
- **L91–L206**: `draw_single_chart(parent, sim_res, ui_font, mono_font, theme)` draws grouped rounded bars (Turnaround, Waiting, Response) per process with top legend, gridlines, value labels, and a rounded bottom summary pill.
- **L207–L328**: `draw_compare_chart(parent, results_by_algo, ui_font, mono_font, theme)` draws a top green winner summary pill and 4 rounded side-by-side panels (**Avg Turnaround**, **Avg Waiting**, **Avg Response**, **CPU Utilization**) highlighting winning algorithms.
- **L329–L493**: `draw_gantt_chart(parent, results_by_algo, ui_font, mono_font, theme, highlight_tick)` draws a proportional multi-row Gantt timeline with rounded process, context-switch (`CS`), and `Idle` blocks, top legend strip, dynamic tick axis, and floating rounded hover tooltips via `<Motion>` hit-boxes.
- **L494–L565**: `draw_instruction_mix_chart(parent, inst_mix, ui_font, mono_font, theme)` draws a proportional rounded horizontal stacked bar and wrapping legend of static x86-64 instruction categories.
- **L566–L833**: `draw_cpu_core_canvas(canvas, sim_res, tick_idx, ui_font, mono_font, theme, asm_lines)` renders the animated **Live CPU Core Lab**:
  - **L577–L606**: Handles empty state, clamps `tick_idx`, maps PIDs to colors, and computes live `done_pids`, `busy_so_far`, `cs_so_far`, and `util_so_far`.
  - **L607–L655**: Draws the left **Ready Queue** rounded panel with color-coded process pills and priorities.
  - **L656–L742**: Draws the center **CPU Core** rounded card with glowing state border (`Executing`, `Context Switch`, `Idle`), active task badge, live readouts (`Current Tick`, `CPU Utilization`, `Context Switches`, `Instruction`), and directional pipeline arrows.
  - **L743–L794**: Draws the right **Waiting on I/O** and **Completed** rounded panels with task badges.
  - **L795–L833**: Draws the bottom **Execution Playhead** mini-timeline with a red vertical scrubber needle tracking `tick_idx`.

### `gui/simulator/main_window.py` (Lines 1–1822)

- **L1–L47**: Module docstring and imports (`os`, `queue`, `re`, `threading`, `tkinter`, `filedialog`, `messagebox`, `ttk`, `traceback`, and all `simulator.*` components).
- **L48–L129**: `SchedulerApp.__init__()`: computes centered screen-aware window geometry (`min(1560, ...)` x `min(940, ...)`), sets `minsize(1160, 740)`, resolves fonts and default `DARK_THEME`, initializes persistent workspace/submode/manual/C-preset/Multi-C/simulation/playback state variables, creates thread-safe `_ui_queue` and in-place widget registries (`_ws_btns`, `_c_submode_btns`, `_preset_btns`, `_multi_tab_btns`, `_drawer_btns`, `_right_tab_btns`, `_live_algo_btns`), builds the UI, and starts `_poll_ui_queue()`.
- **L130–L143**: `_poll_ui_queue()` and `_drain_ui_queue()` execute callbacks posted by background worker threads on the Tkinter main thread every 50 ms.
- **L144–L178**: `_save_c_editor_state()`, `_save_manual_state()`, and `_save_active_state()` safely persist active UI inputs into backing state before workspace/submode/file switches or simulation runs.
- **L179–L244**: `_build_all()`, `_toggle_theme()`, and `_configure_ttk_styles()` build or re-theme the entire window (saving active state first) and configure `Sim.Treeview` styles.
- **L245–L374**: `_build_header()` constructs the rounded top navigation card featuring the CPU emblem, application title/subtitle, segmented workspace switcher (`C Program Studio` / `Manual Workload`), `RR Quantum` and `CS Cost` rounded entry chips, `Light/Dark Theme` button, and `Debug Log` button.
- **L375–L397**: `_switch_workspace(ws)` persists the outgoing workspace, updates header pill colors in-place, and mounts the target left workspace without rebuilding the header or right pane; `_open_debug()` opens or focuses `DebugConsole`.
- **L398–L446**: `_build_body()` creates the horizontal `PanedWindow` (`_left_card` rounded container and `right_wrap`) plus the bottom rounded status bar.
- **L447–L465**: `_mount_left_workspace()` clears only `_left_card.body` and mounts either C Studio or Manual Workload.
- **L466–L577**: `_build_c_studio_left()` and `_load_active_c_into_editor()` build the C Studio pane (`Single / Fork C` vs `Multi-C Suite` toggle, `Open .c` / `Save .c`, `_c_toolbar_host`, rounded `CCodeEditor`, `-O0/-O1/-O2` & tick-scale dropdowns, `Compile, Profile & Simulate` button, bottom telemetry drawer, and single-process banner host).
- **L578–L644**: `_populate_c_toolbar()` renders preset pills (`Single C`) or delegates to `_build_multi_c_bar()`; `_refresh_single_proc_banner()` shows or hides the `Clone 4x` helper banner positioned cleanly above `_c_drawer`.
- **L645–L776**: `_build_multi_c_bar()`, `_sync_multi_meta()`, `_refresh_multi_meta_fields()`, and `_select_multi_c(idx)` render wrapping rounded Multi-C file pills, `+ Add`/`Remove` buttons, and `File:`/`Arrival:`/`Priority:` metadata fields; `_select_multi_c` saves the current editor code **before** changing `_multi_selected_idx`, guards metadata updates with `_loading_multi_meta`, updates pill highlights in-place, and loads the selected file into `_c_editor`.
- **L777–L840**: `_add_multi_c()`, `_del_multi_c()`, `_switch_c_submode(sub)`, and `_load_c_preset(pname)` manage Multi-C file creation/deletion, Single/Multi submode switching (saving outgoing editor code before changing submode), and preset loading with in-place button styling.
- **L841–L873**: `_load_c_file()` and `_save_c_file()` open/save `.c` files via native file dialogs and sync metadata/tab labels.
- **L874–L969**: `_build_c_drawer()`, `_set_drawer_tab(tab)`, and `_render_drawer_content()` manage the rounded bottom drawer (`Program Output & GCC`, `Extracted Bursts`, `x86-64 Assembly`) in-place.
- **L970–L1153**: `_build_manual_left()` and manual workload handlers (`_set_manual_mode`, `_set_manual_algo`, `_add_manual_row`, `_del_manual_row`, `_clear_manual`, `_paste_manual`) render the integer-validated manual process table with spreadsheet clipboard paste support.
- **L1154–L1249**: `_build_right_panel()`, `_mount_right_tab_body()`, and `_set_right_tab(tab)` build the 4 rounded KPI summary cards, right view tabs (`Comparison & Gantt`, `Live CPU Core Lab`, `Hardware Profile`), and swap right-side views in-place without disturbing the left editor.
- **L1250–L1424**: `_build_compare_view()`, `_build_cpu_lab_view()`, and `_build_telemetry_view()` construct the Gantt/chart/benchmark cards, CPU Core Lab playback controls/canvas/table, and x86-64 instruction mix/process telemetry views.
- **L1425–L1609**: Input validation (`_parse_int_field`, `_parse_tick_scale`), background C compilation/profiling/simulation pipeline (`_run_c_pipeline`, `_restore_c_run_button`, `_on_c_success`, `_clone_single_to_workload`), background manual simulation pipeline (`_run_manual_pipeline`, `_on_manual_success`), and error handlers (`_on_compile_error`, `_on_runtime_error`).
- **L1610–L1746**: View refreshers (`_refresh_kpi_cards`, `_refresh_right_views`, `_refresh_cpu_lab_view`, `_redraw_cpu_canvas`, `_select_live_algo`) update KPIs, charts, Treeviews, and the CPU Core Lab canvas.
- **L1747–L1822**: Playback engine (`_sync_tick_label`, `_on_scrub_tick`, `_reset_playback`, `_step_playback`, `_toggle_playback`, `_advance_playback`, `_stop_playback`) and `_set_status()` handle timeline scrubbing, variable-speed auto-play (`0.5x`–`4x`), clean timer cancellation, and status bar updates.

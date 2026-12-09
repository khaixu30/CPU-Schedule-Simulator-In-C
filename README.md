# CPU Scheduling Simulator

A desktop CPU Scheduling Simulator combining a **C11 scheduling engine** with a **Python Tkinter graphical studio** capable of compiling real C programs (`gcc`), profiling their kernel execution (`strace`) and machine instructions (`objdump`), and simulating five classic OS scheduling algorithms tick by tick.

---

## Key Features

- **Real C Program Studio (Single / Fork & Multi-C Suite)**
  - Write, edit, open, or save C programs with live syntax highlighting and a synchronized line-number gutter.
  - Built-in presets demonstrating classic OS phenomena: **Convoy Effect (`fork`)**, **CPU vs I/O Mix (`fork`)**, **Matrix & Sort (`fork`)**, **Single C Program**, and a **4-file Multi-C Suite** (`prime_sieve.c`, `io_sensor.c`, `bubble_sort.c`, `quick_hash.c`).
  - Compiles user C code with `gcc`, disassembles ELF machine instructions via `objdump -d -M intel`, and traces real CPU bursts, `usleep`/I/O waits, and `fork()` child processes via `strace -ff`.
- **Manual Workload Lab**
  - Enter custom processes (PID, Arrival, CPU Burst, Priority, I/O Wait) or paste rows directly from spreadsheets/text.
  - Run a single algorithm or compare all five side by side.
- **Five Scheduling Algorithms in Native C11**
  1. **FCFS** — First-Come, First-Served (non-preemptive)
  2. **SJF** — Shortest Job First (non-preemptive)
  3. **Priority** — Non-Preemptive Priority (lower value = higher priority)
  4. **SRTF** — Shortest Remaining Time First (preemptive)
  5. **RR** — Round Robin (preemptive with configurable time quantum)
- **Interactive Visualizations & Tick-by-Tick CPU Lab**
  - **KPI Summary Cards**: Highlights best algorithm, lowest average waiting time, CPU utilization, and response/context switch counts.
  - **Proportional Gantt Timeline**: Rounded execution bars showing CPU runs, context switches (`CS`), and idle intervals with hover tooltips.
  - **Comparison & Single-Algorithm Bar Charts**: Visualizes Turnaround, Waiting, Response, and CPU Utilization across algorithms.
  - **Live CPU Core Lab**: Step forward, reset, scrub, or auto-play (`0.5x`–`4x`) through every clock tick to watch processes move between **Ready Queue**, **CPU Core**, **Waiting on I/O**, and **Completed**.
  - **Hardware Profile & Telemetry**: Inspect x86-64 instruction mix (ALU, Memory, Branch, Call/Ret) and per-process real CPU/I/O timings.
  - **Dual Light & Dark Themes** + **Real-Time Debug Log Viewer**.

---

## Project Structure

```text
CPU Scheduling Simulator/
├── .gitignore                        # Ignores build artifacts, __pycache__, and logs
├── Makefile                          # Root build & launch targets (build, run, clean)
├── run.sh                            # One-command build & launch script for Linux
├── README.md                         # Project documentation & usage guide
├── PROJECT_EXPLANATION.md            # Complete line-by-line code walkthrough
│
├── core/                             # Native C11 scheduling & simulation engine
│   ├── Makefile                      # Compiles C sources into core/build/scheduler
│   ├── include/
│   │   ├── algorithms.h              # Declarations for FCFS, SJF, Priority, SRTF, RR
│   │   ├── cpu_sim.h                 # Multi-burst tick simulator structs & entrypoint
│   │   ├── io.h                      # Stdin/stdout protocol helpers
│   │   └── scheduler.h               # Process struct, AlgorithmType enum, core helpers
│   └── src/
│       ├── main.c                    # CLI dispatcher (standard mode vs --cpu-sim)
│       ├── io.c                      # Line-oriented stdin parser & stdout printer
│       ├── scheduler.c               # Swap, bubble sort, sequential sim, stats computation
│       ├── fcfs.c                    # First-Come, First-Served implementation
│       ├── sjf.c                     # Non-preemptive Shortest Job First
│       ├── priority.c                # Non-preemptive Priority scheduling
│       ├── srtf.c                    # Preemptive Shortest Remaining Time First
│       ├── round_robin.c             # Preemptive Round Robin with circular ready queue
│       └── cpu_sim.c                 # Cycle-accurate CPU + I/O + context-switch simulator
│
└── gui/                              # Python Tkinter frontend
    ├── main.py                       # Application entry point
    └── simulator/
        ├── __init__.py               # Package marker
        ├── config.py                 # Repo paths, Dark/Light palettes, font resolver, logging
        ├── models.py                 # Dataclasses, timeline builder, built-in C presets
        ├── backend.py                # Subprocess bridge to core/build/scheduler
        ├── c_profiler.py             # gcc compiler, objdump disassembler, strace profiler
        ├── widgets.py                # RoundedCanvas cards & pill buttons
        ├── code_editor.py            # Syntax-highlighted C editor with line-number gutter
        ├── charts.py                 # Gantt, comparison, instruction mix, & CPU Core Lab
        ├── debug_console.py          # Live log viewer window (logs/scheduler_debug.log)
        └── main_window.py            # Main application window & state management
```

---

## Diagram

[![Architecture diagram of khaixu30/cpu-schedule-simulator-in-c](https://gitdiagram.com/khaixu30/cpu-schedule-simulator-in-c/diagram.png)](https://gitdiagram.com/khaixu30/cpu-schedule-simulator-in-c?utm_source=readme&utm_medium=picture)

---

## Requirements (Linux)

- **C Compiler & Make**: `gcc` (C11 support), `make`
- **Python 3 & Tkinter** (no third-party `pip` packages required):
  - **Ubuntu / Debian**: `sudo apt install build-essential python3 python3-tk strace binutils`
  - **Fedora**: `sudo dnf install gcc make python3 python3-tkinter strace binutils`
  - **Arch Linux**: `sudo pacman -S base-devel python tk strace binutils`

> `strace` and `binutils` (`objdump`) are used by the C Program Studio for real syscall burst tracing and x86-64 disassembly. If `strace` is unavailable, the profiler falls back to wall-clock timing.

---

## Quick Start

### Option 1: Using `run.sh`

```bash
chmod +x run.sh
./run.sh
```

### Option 2: Using `make`

```bash
make run
```

### Option 3: Manual Build & Launch

```bash
make -C core
python3 gui/main.py
```

---

## C Engine CLI Protocol

The compiled binary `core/build/scheduler` supports two stdin/stdout protocols:

### 1. Standard Single-Burst Mode (`./core/build/scheduler`)

Input (one integer per line on `stdin`):
1. `algo` (`1`=FCFS, `2`=SJF, `3`=Priority, `4`=SRTF, `5`=Round Robin)
2. `n_proc` (`0 <= n_proc <= 20`)
3. For each process: `pid`, `arrival`, `burst`, `priority`
4. If `algo == 5` (Round Robin): `quantum`

Output (`stdout`):
- `<pid> <completion> <turnaround> <waiting>` per process
- Terminated by `DONE`

### 2. Multi-Burst Cycle-Accurate Mode (`./core/build/scheduler --cpu-sim`)

Input (`stdin`):
- Header line: `<algo> <n_proc> <quantum> <cs_cost>`
- Next `n_proc` lines: `<pid> <arrival> <priority> <n_bursts> <cpu0> [<io0> <cpu1> ...]`

Output (`stdout`):
- `PROC <pid> <completion> <turnaround> <waiting> <response> <total_cpu> <total_io>`
- `SUMMARY <makespan> <busy_ticks> <idle_ticks> <cs_ticks> <context_switches> <util_x100>`
- `TRACE <tick> <RUN|CS|IDLE> <pid_or_-1> <ready_csv_or_-> <blocked_csv_or_->`
- Terminated by `DONE`

---

## Code Walkthrough

For a complete, line-by-line explanation of every file in this project, see [`PROJECT_EXPLANATION.md`](PROJECT_EXPLANATION.md).

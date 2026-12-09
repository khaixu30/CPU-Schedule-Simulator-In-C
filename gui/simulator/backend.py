"""Subprocess bridge to the compiled Linux C scheduler (core/build/scheduler)."""

import os
import subprocess
from typing import Dict, List

from .config import (
    ALGO_FLAGS,
    C_EXE,
    CORE_DIR,
    DEFAULT_QUANTUM,
    LOG_FILE,
    MAX_PROC,
    log,
    log_sep,
)
from .models import (
    BurstProcess,
    CpuSimResult,
    CpuTick,
    Process,
    build_segments_from_ticks,
)


def _ensure_binary() -> None:
    log.debug("Binary path : %s", C_EXE)
    if not os.path.isfile(C_EXE):
        log.error("C scheduler binary not found at %s", C_EXE)
        raise FileNotFoundError(
            f"C scheduler binary not found:\n{C_EXE}\n\n"
            f"Build it on Linux first:\n"
            f"  make -C \"{CORE_DIR}\""
        )
    if not os.access(C_EXE, os.X_OK):
        log.error("Binary is not executable: %s", C_EXE)
        raise PermissionError(
            f"C scheduler binary is not executable:\n{C_EXE}\n\n"
            f"Run: chmod +x \"{C_EXE}\""
        )


def run_c_scheduler(
    algo: str,
    procs: List[Process],
    quantum: int = DEFAULT_QUANTUM,
) -> List[Process]:
    """Execute core/build/scheduler with stdin payload and parse its stdout results."""
    log_sep(f"run_c_scheduler  algo={algo}  n_proc={len(procs)}  quantum={quantum}")

    if len(procs) > MAX_PROC:
        raise ValueError(
            f"Process count ({len(procs)}) exceeds MAX_PROC ({MAX_PROC})."
        )

    _ensure_binary()
    log.debug("Binary found (size=%d bytes)", os.path.getsize(C_EXE))

    algo_flag = ALGO_FLAGS.get(algo, "1")
    lines = [algo_flag, str(len(procs))]
    for p in procs:
        lines.extend([str(p.pid), str(p.arrival), str(p.burst), str(p.priority)])
    if algo == "RR":
        lines.append(str(max(int(quantum), 1)))
    payload = "\n".join(lines) + "\n"

    log.debug("--- STDIN PAYLOAD ---")
    for i, ln in enumerate(payload.splitlines(), 1):
        log.debug("  line %2d : %s", i, ln)

    try:
        proc = subprocess.run(
            [C_EXE],
            input=payload,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except subprocess.TimeoutExpired:
        log.error("Subprocess timed out after 10 s")
        raise RuntimeError("C scheduler timed out (>10 s).")
    except OSError as exc:
        log.error("Subprocess launch failed: %s", exc)
        raise RuntimeError(f"Failed to launch C scheduler:\n{exc}")

    log.debug("Return code : %d", proc.returncode)
    for i, ln in enumerate(proc.stdout.splitlines(), 1):
        log.debug("  stdout line %2d : %s", i, ln)

    if proc.stderr.strip():
        log.warning("--- STDERR ---")
        for ln in proc.stderr.splitlines():
            log.warning("  stderr : %s", ln)

    if proc.returncode != 0:
        err = proc.stderr.strip() or f"exit code {proc.returncode}"
        raise RuntimeError(
            f"C scheduler exited with code {proc.returncode}.\n\n"
            f"STDERR:\n{err}\n\n"
            f"Check {LOG_FILE} for details."
        )

    if not proc.stdout.strip():
        raise RuntimeError(
            f"C scheduler returned empty stdout.\n\n"
            f"Check {LOG_FILE} for details."
        )

    results = _parse_output(proc.stdout, procs)
    if not results:
        raise RuntimeError(
            f"C scheduler output could not be parsed.\n\n"
            f"Raw stdout:\n{proc.stdout}\n\n"
            f"Check {LOG_FILE} for details."
        )

    log_sep("run_c_scheduler COMPLETE")
    return results


def _parse_output(stdout: str, procs: List[Process]) -> List[Process]:
    """Parse `<pid> <completion> <turnaround> <waiting>` lines until `DONE`."""
    pid_map = {p.pid: p for p in procs}
    results: List[Process] = []
    skipped: List[str] = []

    for ln in stdout.splitlines():
        stripped = ln.strip()
        if stripped in ("DONE", ""):
            continue

        parts = stripped.split()
        if len(parts) < 4:
            skipped.append(ln)
            continue

        try:
            pid_, ct, tat, wt = (
                int(parts[0]),
                int(parts[1]),
                int(parts[2]),
                int(parts[3]),
            )
        except ValueError as exc:
            log.warning("Parse error on line %r: %s", ln, exc)
            skipped.append(ln)
            continue

        base = pid_map.get(pid_, Process(pid_, 0, 0))
        item = Process(
            pid=base.pid,
            arrival=base.arrival,
            burst=base.burst,
            priority=base.priority,
            completion=ct,
            turnaround=tat,
            waiting=wt,
        )
        results.append(item)
        log.debug("  parsed pid=%d ct=%d tat=%d wt=%d", pid_, ct, tat, wt)

    if skipped:
        log.warning("Skipped %d output line(s): %s", len(skipped), skipped)

    return results


def run_cpu_sim(
    algo: str,
    procs: List[BurstProcess],
    quantum: int = DEFAULT_QUANTUM,
    cs_cost: int = 0,
) -> CpuSimResult:
    """Execute `core/build/scheduler --cpu-sim` for cycle-accurate CPU + I/O + CS simulation."""
    log_sep(
        f"run_cpu_sim  algo={algo}  n_proc={len(procs)}  quantum={quantum}  cs_cost={cs_cost}"
    )

    if len(procs) > MAX_PROC:
        raise ValueError(
            f"Process count ({len(procs)}) exceeds MAX_PROC ({MAX_PROC})."
        )

    _ensure_binary()

    algo_flag = ALGO_FLAGS.get(algo, "1")
    lines = [f"{algo_flag} {len(procs)} {max(int(quantum), 1)} {max(int(cs_cost), 0)}"]
    for p in procs:
        bursts = p.bursts[:32] if p.bursts else [1]
        b_str = " ".join(str(max(0, int(b))) for b in bursts)
        lines.append(f"{p.pid} {max(0, int(p.arrival))} {max(0, int(p.priority))} {len(bursts)} {b_str}")

    payload = "\n".join(lines) + "\n"
    log.debug("CPU-SIM payload:\n%s", payload)

    try:
        proc = subprocess.run(
            [C_EXE, "--cpu-sim"],
            input=payload,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("C CPU simulator timed out (>10 s).")
    except OSError as exc:
        raise RuntimeError(f"Failed to launch C CPU simulator:\n{exc}")

    if proc.returncode != 0:
        err = proc.stderr.strip() or f"exit code {proc.returncode}"
        raise RuntimeError(f"C CPU simulator failed ({proc.returncode}): {err}")

    return _parse_cpu_sim_output(algo, proc.stdout, procs)


def _parse_cpu_sim_output(
    algo: str,
    stdout: str,
    base_procs: List[BurstProcess],
) -> CpuSimResult:
    base_map: Dict[int, BurstProcess] = {p.pid: p for p in base_procs}
    out_procs: List[BurstProcess] = []
    ticks: List[CpuTick] = []

    makespan = 0
    busy_ticks = 0
    idle_ticks = 0
    cs_ticks = 0
    context_switches = 0
    cpu_util = 0.0

    for raw in stdout.splitlines():
        ln = raw.strip()
        if not ln or ln == "DONE":
            continue
        parts = ln.split()
        tag = parts[0]

        if tag == "PROC" and len(parts) >= 8:
            pid_ = int(parts[1])
            base = base_map.get(pid_)
            bp = BurstProcess(
                pid=pid_,
                name=base.name if base else f"P{pid_}",
                arrival=base.arrival if base else 0,
                priority=base.priority if base else 0,
                bursts=list(base.bursts) if base else [int(parts[6])],
                real_cpu_ms=base.real_cpu_ms if base else 0.0,
                real_io_ms=base.real_io_ms if base else 0.0,
                real_wall_ms=base.real_wall_ms if base else 0.0,
                instruction_count=base.instruction_count if base else 0,
                syscall_count=base.syscall_count if base else 0,
                completion=int(parts[2]),
                turnaround=int(parts[3]),
                waiting=int(parts[4]),
                response=int(parts[5]),
                total_cpu=int(parts[6]),
                total_io=int(parts[7]),
            )
            out_procs.append(bp)

        elif tag == "SUMMARY" and len(parts) >= 7:
            makespan = int(parts[1])
            busy_ticks = int(parts[2])
            idle_ticks = int(parts[3])
            cs_ticks = int(parts[4])
            context_switches = int(parts[5])
            cpu_util = int(parts[6]) / 100.0

        elif tag == "TRACE" and len(parts) >= 6:
            tick_num = int(parts[1])
            state = parts[2]
            run_pid = int(parts[3])
            ready_pids = [] if parts[4] == "-" else [int(x) for x in parts[4].split(",") if x]
            blocked_pids = [] if parts[5] == "-" else [int(x) for x in parts[5].split(",") if x]
            ticks.append(
                CpuTick(
                    tick=tick_num,
                    state=state,
                    running_pid=run_pid,
                    ready_pids=ready_pids,
                    blocked_pids=blocked_pids,
                )
            )

    n = len(out_procs)
    avg_tat = sum(p.turnaround for p in out_procs) / n if n else 0.0
    avg_wt = sum(p.waiting for p in out_procs) / n if n else 0.0
    avg_rt = sum(p.response for p in out_procs) / n if n else 0.0
    throughput = (n / makespan) if makespan > 0 else 0.0
    timeline = build_segments_from_ticks(ticks)

    log_sep(f"run_cpu_sim COMPLETE  algo={algo}  makespan={makespan}  util={cpu_util:.1f}%")
    return CpuSimResult(
        algo=algo,
        processes=out_procs,
        makespan=makespan,
        busy_ticks=busy_ticks,
        idle_ticks=idle_ticks,
        cs_ticks=cs_ticks,
        context_switches=context_switches,
        cpu_util=cpu_util,
        throughput=throughput,
        avg_tat=avg_tat,
        avg_wt=avg_wt,
        avg_rt=avg_rt,
        timeline=timeline,
        ticks=ticks,
    )

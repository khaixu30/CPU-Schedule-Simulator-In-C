"""Real C compiler, x86-64 disassembly inspector, and Linux strace CPU profiler."""

import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .config import MAX_PROC, log, log_sep
from .models import BurstProcess, CProfileReport, InstructionMix


class CompileError(RuntimeError):
    """Raised when gcc fails to compile the user's C source code."""


# ─── Regexes & Classification Tables ────────────────────────────────
_FUNC_HDR_RE = re.compile(r"^[0-9a-fA-F]+\s+<([^>]+)>:\s*$")
_INSN_RE = re.compile(r"^\s*[0-9a-fA-F]+:\s+(?:[0-9a-fA-F]{2}\s+)+\s*([a-zA-Z0-9_.]+)(.*)$")

_CRT_FUNCS = {
    "_init", "_fini", "_start", "deregister_tm_clones", "register_tm_clones",
    "__do_global_dtors_aux", "frame_dummy", "__libc_csu_init", "__libc_csu_fini",
    "_dl_relocate_static_pie",
}

_ALU_MNEM = {
    "add", "sub", "imul", "mul", "idiv", "div", "inc", "dec", "and", "or",
    "xor", "not", "neg", "shl", "shr", "sar", "sal", "rol", "ror", "cmp",
    "test", "lea", "cdqe", "cdq", "cqo", "sbb", "adc", "pxor", "addsd",
    "mulsd", "subsd", "divsd", "addss", "mulss", "subss", "divss", "sete",
    "setne", "setl", "setle", "setg", "setge", "bts", "btr", "bsf", "bsr",
}
_MEM_MNEM = {
    "mov", "movsxd", "movsx", "movzx", "movabs", "movsd", "movss", "movaps",
    "movups", "movdqa", "movdqu", "push", "pop", "xchg", "cmove", "cmovne",
    "cmovl", "cmovle", "cmovg", "cmovge", "cmova", "cmovb",
}
_BRANCH_MNEM = {
    "jmp", "je", "jne", "jz", "jnz", "jl", "jle", "jg", "jge", "ja", "jae",
    "jb", "jbe", "js", "jns", "jo", "jno", "jp", "jnp", "loop", "loope", "loopne",
}
_CALL_MNEM = {"call", "ret", "retq", "syscall", "int", "leave", "endbr64"}

_TRAIL_DUR_RE = re.compile(r"\s+<([\d.]+)>\s*$")
_SYSCALL_RE = re.compile(
    r"^(\d+\.\d+)\s+([a-zA-Z0-9_]+)\((.*)\)\s*=\s*([^\s]+)(?:\s+.*)?$"
)
_UNFINISHED_RE = re.compile(
    r"^(\d+\.\d+)\s+([a-zA-Z0-9_]+)\((.*?)\s*<unfinished \.\.\.>\s*$"
)
_RESUMED_RE = re.compile(
    r"^(\d+\.\d+)\s+<\.\.\.\s+([a-zA-Z0-9_]+)\s+resumed>.*?\)\s*=\s*([^\s]+)(?:\s+.*)?$"
)
_SIGCHLD_RE = re.compile(
    r"si_pid=(\d+).*?si_utime=(\d+).*?si_stime=(\d+)"
)


@dataclass
class _RawTraceProc:
    os_pid: int
    name: str
    arrival_us: float
    priority: int = 0
    bursts_us: List[Tuple[str, float]] = field(default_factory=list)  # ("CPU"|"IO", us)
    syscall_count: int = 0
    utime_cs: int = 0
    stime_cs: int = 0
    is_child: bool = False


def compile_c_source(
    source_code: str,
    work_dir: str,
    name: str = "program",
    opt_level: str = "-O0",
) -> Tuple[str, float, int, str]:
    """Compile C source code with gcc into `work_dir` and return (bin_path, ms, size, output)."""
    gcc = shutil.which("gcc")
    if not gcc:
        raise RuntimeError("`gcc` compiler not found in PATH.")

    safe_name = re.sub(r"[^a-zA-Z0-9_]", "_", name) or "program"
    src_path = os.path.join(work_dir, f"{safe_name}.c")
    bin_path = os.path.join(work_dir, safe_name)

    with open(src_path, "w", encoding="utf-8") as handle:
        handle.write(source_code)

    opt = opt_level if opt_level in ("-O0", "-O1", "-O2", "-O3") else "-O0"
    cmd = [gcc, opt, "-Wall", "-Wextra", "-pthread", src_path, "-o", bin_path, "-lm"]
    t0 = time.perf_counter()
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    compile_ms = (time.perf_counter() - t0) * 1000.0

    diag = "\n".join(x for x in (res.stdout.strip(), res.stderr.strip()) if x)
    if res.returncode != 0:
        raise CompileError(diag or f"gcc exited with code {res.returncode}")

    size = os.path.getsize(bin_path) if os.path.isfile(bin_path) else 0
    return bin_path, compile_ms, size, diag


def analyze_binary_disassembly(binary_path: str) -> InstructionMix:
    """Inspect compiled ELF binary using `objdump -d -M intel`."""
    mix = InstructionMix()
    objdump = shutil.which("objdump")
    if not objdump or not os.path.isfile(binary_path):
        return mix

    res = subprocess.run(
        [objdump, "-d", "-M", "intel", binary_path],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if res.returncode != 0:
        return mix

    in_user_func = False
    for raw in res.stdout.splitlines():
        m_hdr = _FUNC_HDR_RE.match(raw)
        if m_hdr:
            fn_name = m_hdr.group(1)
            in_user_func = (
                fn_name not in _CRT_FUNCS
                and "@plt" not in fn_name
                and not fn_name.startswith("__")
                and not fn_name.startswith(".")
            )
            if in_user_func:
                mix.functions.append(fn_name)
                if len(mix.asm_lines) < 220:
                    mix.asm_lines.append(f"<{fn_name}>:")
            continue

        if not in_user_func:
            continue

        if not raw.strip():
            in_user_func = False
            if len(mix.asm_lines) < 220:
                mix.asm_lines.append("")
            continue

        m_insn = _INSN_RE.match(raw)
        if not m_insn:
            continue

        mnem = m_insn.group(1).lower()
        ops = m_insn.group(2).strip()
        if mnem in _ALU_MNEM:
            mix.alu += 1
        elif mnem in _MEM_MNEM:
            mix.memory += 1
        elif mnem in _BRANCH_MNEM:
            mix.branch += 1
        elif mnem in _CALL_MNEM:
            mix.call_sys += 1
        else:
            mix.other += 1

        if len(mix.asm_lines) < 220:
            mix.asm_lines.append(f"  {mnem:<8s} {ops}")

    return mix


def _parse_strace_dir(
    trace_prefix: str,
    base_name: str,
) -> Tuple[List[_RawTraceProc], bool]:
    """Parse per-PID `strace -ff` files into raw CPU/I/O burst profiles."""
    directory = os.path.dirname(trace_prefix)
    prefix_base = os.path.basename(trace_prefix) + "."

    pid_files: List[Tuple[int, str]] = []
    for fname in os.listdir(directory):
        if fname.startswith(prefix_base):
            suffix = fname[len(prefix_base):]
            if suffix.isdigit():
                pid_files.append((int(suffix), os.path.join(directory, fname)))
    pid_files.sort(key=lambda item: item[0])

    if not pid_files:
        return [], False

    child_clone_ts: Dict[int, float] = {}
    sigchld_cpu: Dict[int, Tuple[int, int]] = {}
    events_by_pid: Dict[int, List[Tuple[float, str, str, str, float]]] = {}

    for os_pid, fpath in pid_files:
        evs: List[Tuple[float, str, str, str, float]] = []
        unfinished: Dict[str, float] = {}
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as handle:
                lines = handle.readlines()
        except OSError:
            continue

        for raw in lines:
            line = raw.strip()
            if not line:
                continue

            m_sig = _SIGCHLD_RE.search(line)
            if m_sig:
                cpid = int(m_sig.group(1))
                sigchld_cpu[cpid] = (int(m_sig.group(2)), int(m_sig.group(3)))
                continue

            m_unf = _UNFINISHED_RE.match(line)
            if m_unf:
                unfinished[m_unf.group(2)] = float(m_unf.group(1))
                continue

            dur_s = 0.0
            m_dur = _TRAIL_DUR_RE.search(line)
            if m_dur:
                dur_s = float(m_dur.group(1))
                line_core = line[:m_dur.start()]
            else:
                line_core = line

            m_res = _RESUMED_RE.match(line_core)
            if m_res:
                end_ts = float(m_res.group(1))
                sysname = m_res.group(2)
                ret = m_res.group(3)
                start_ts = unfinished.pop(sysname, max(0.0, end_ts - dur_s))
                evs.append((start_ts, sysname, "", ret, dur_s))
                continue

            m_sys = _SYSCALL_RE.match(line_core)
            if m_sys:
                ts = float(m_sys.group(1))
                sysname = m_sys.group(2)
                args = m_sys.group(3)
                ret = m_sys.group(4)
                evs.append((ts, sysname, args, ret, dur_s))
                if sysname == "clone" and ret.isdigit():
                    child_clone_ts[int(ret)] = ts

        events_by_pid[os_pid] = evs

    if not events_by_pid:
        return [], False

    root_pid = pid_files[0][0]
    global_t0 = min(
        (evs[0][0] for evs in events_by_pid.values() if evs),
        default=0.0,
    )

    raw_procs: List[_RawTraceProc] = []
    has_children = any(pid != root_pid for pid in events_by_pid)

    for idx, (os_pid, evs) in enumerate(sorted(events_by_pid.items())):
        if not evs:
            continue
        is_child = (os_pid != root_pid)
        start_ts = child_clone_ts.get(os_pid, evs[0][0])
        arrival_us = max(0.0, (start_ts - global_t0) * 1e6)

        priority = 0
        bursts: List[Tuple[str, float]] = []
        cursor = start_ts
        past_elf_read = is_child  # children don't run execve ELF read
        post_clone_cpu_us = 0.0
        seen_clone = False
        has_user_write = False
        tag_label: Optional[str] = None

        for ts, sysname, args, _ret, dur_s in evs:
            if not past_elf_read and sysname == "read" and "\\177ELF" in args:
                cursor = ts + dur_s
                past_elf_read = True
                continue
            past_elf_read = True

            if sysname == "setpriority":
                m_prio = re.search(r",\s*(-?\d+)\s*$", args)
                if m_prio:
                    priority = max(0, int(m_prio.group(1)))

            if sysname == "write" and not tag_label:
                m_tag = re.search(r'"\[([A-Za-z0-9_:-]+)\]', args)
                if m_tag:
                    tag_label = m_tag.group(1)

            dt_us = max(0.0, (ts - cursor) * 1e6)
            dur_us = max(0.0, dur_s * 1e6)

            if seen_clone and sysname not in ("wait4", "clone", "clock_nanosleep", "nanosleep"):
                post_clone_cpu_us += dt_us
            if sysname == "clone":
                seen_clone = True

            if dt_us > 0.0:
                if bursts and bursts[-1][0] == "CPU":
                    bursts[-1] = ("CPU", bursts[-1][1] + dt_us)
                else:
                    bursts.append(("CPU", dt_us))

            is_sleep = sysname in ("nanosleep", "clock_nanosleep")
            is_io = sysname in ("write", "read") and (dur_us >= 150.0 or sysname == "read")
            if is_sleep or is_io:
                if bursts and bursts[-1][0] == "IO":
                    bursts[-1] = ("IO", bursts[-1][1] + dur_us)
                else:
                    bursts.append(("IO", dur_us))
            if sysname == "write":
                has_user_write = True

            cursor = max(cursor, ts + dur_s)

        # Skip pure spawner/waiter parent when child processes exist
        if has_children and not is_child:
            if post_clone_cpu_us < 3000.0 and not has_user_write:
                continue

        # Ensure at least one CPU burst
        if not any(kind == "CPU" for kind, _ in bursts):
            ut, st = sigchld_cpu.get(os_pid, (0, 0))
            fallback_us = max(500.0, (ut + st) * 10000.0)
            bursts.insert(0, ("CPU", fallback_us))

        ut, st = sigchld_cpu.get(os_pid, (0, 0))
        if tag_label:
            pname = tag_label
        elif not has_children:
            pname = base_name
        elif not is_child:
            pname = f"{base_name}#P"
        else:
            pname = f"Child-{idx}"
        raw_procs.append(
            _RawTraceProc(
                os_pid=os_pid,
                name=pname,
                arrival_us=arrival_us,
                priority=priority,
                bursts_us=bursts,
                syscall_count=len(evs),
                utime_cs=ut,
                stime_cs=st,
                is_child=is_child,
            )
        )

    return raw_procs, has_children


def _run_without_strace(binary_path: str, base_name: str) -> Tuple[List[_RawTraceProc], str, str, float]:
    """Fallback profiler when strace is unavailable."""
    t0 = time.perf_counter()
    res = subprocess.run([binary_path], capture_output=True, text=True, timeout=8)
    wall_ms = (time.perf_counter() - t0) * 1000.0
    raw = _RawTraceProc(
        os_pid=1,
        name=base_name,
        arrival_us=0.0,
        priority=0,
        bursts_us=[("CPU", max(1000.0, wall_ms * 1000.0))],
        syscall_count=0,
    )
    return [raw], res.stdout, res.stderr, wall_ms


def _choose_tick_scale_us(raw_procs: List[_RawTraceProc], requested_ms: Optional[float]) -> float:
    """Choose a clean microsecond-per-tick scale so charts stay readable."""
    if requested_ms is not None and requested_ms > 0:
        return requested_ms * 1000.0

    totals = [sum(us for _, us in rp.bursts_us) for rp in raw_procs if rp.bursts_us]
    max_total = max(totals, default=1000.0)
    candidates = [100.0, 200.0, 250.0, 500.0, 1000.0, 2000.0, 2500.0, 5000.0, 10000.0, 20000.0, 50000.0]
    for c in candidates:
        if max_total / c <= 28.0:
            return c
    return max(50000.0, max_total / 25.0)


def _quantize_raw_procs(
    raw_procs: List[_RawTraceProc],
    tick_us: float,
    inst_count: int,
    arrival_overrides: Optional[Dict[int, int]] = None,
    priority_overrides: Optional[Dict[int, int]] = None,
) -> List[BurstProcess]:
    """Convert raw microsecond burst profiles into clean integer-tick BurstProcess objects."""
    if not raw_procs:
        return []

    raw_procs = raw_procs[:MAX_PROC]
    min_arr_ticks = min(int(round(rp.arrival_us / tick_us)) for rp in raw_procs)

    result: List[BurstProcess] = []
    for idx, rp in enumerate(raw_procs):
        sim_pid = idx + 1
        arr_tick = max(0, int(round(rp.arrival_us / tick_us)) - min_arr_ticks)
        if arrival_overrides and idx in arrival_overrides:
            arr_tick = max(0, arrival_overrides[idx])

        prio = rp.priority
        if priority_overrides and idx in priority_overrides:
            prio = max(0, priority_overrides[idx])

        # Fold consecutive CPU bursts and drop negligible I/O noise (< 0.35 ticks)
        folded: List[Tuple[str, float]] = []
        for kind, us in rp.bursts_us:
            if kind == "IO" and us < 0.35 * tick_us:
                continue
            if folded and folded[-1][0] == kind:
                folded[-1] = (kind, folded[-1][1] + us)
            else:
                folded.append((kind, us))

        if not folded or folded[0][0] != "CPU":
            folded.insert(0, ("CPU", tick_us))

        bursts_ticks: List[int] = []
        for kind, us in folded:
            t_val = max(1, int(round(us / tick_us)))
            bursts_ticks.append(t_val)

        if len(bursts_ticks) > 32:
            bursts_ticks = bursts_ticks[:31]
            if len(bursts_ticks) % 2 == 0:
                bursts_ticks = bursts_ticks[:-1]

        real_cpu_ms = sum(us for k, us in rp.bursts_us if k == "CPU") / 1000.0
        real_io_ms = sum(us for k, us in rp.bursts_us if k == "IO") / 1000.0

        result.append(
            BurstProcess(
                pid=sim_pid,
                name=rp.name,
                arrival=arr_tick,
                priority=prio,
                bursts=bursts_ticks,
                real_cpu_ms=real_cpu_ms,
                real_io_ms=real_io_ms,
                real_wall_ms=real_cpu_ms + real_io_ms,
                instruction_count=inst_count,
                syscall_count=rp.syscall_count,
                total_cpu=sum(bursts_ticks[0::2]),
                total_io=sum(bursts_ticks[1::2]),
            )
        )

    return result


def profile_c_program(
    source_code: str,
    opt_level: str = "-O0",
    tick_scale_ms: Optional[float] = None,
    name: str = "program",
) -> CProfileReport:
    """Compile, disassemble, execute under strace, and profile a single/fork C program."""
    log_sep(f"profile_c_program  name={name}  opt={opt_level}")
    notes: List[str] = []

    with tempfile.TemporaryDirectory(prefix="cpusim_") as tmpdir:
        bin_path, compile_ms, bin_size, comp_diag = compile_c_source(
            source_code, tmpdir, name=name, opt_level=opt_level
        )
        inst_mix = analyze_binary_disassembly(bin_path)

        strace = shutil.which("strace")
        if strace:
            trace_prefix = os.path.join(tmpdir, "tr")
            cmd = [
                strace, "-ff", "-ttt", "-T",
                "-e", "trace=process,write,read,nanosleep,clock_nanosleep,setpriority,sched_yield",
                "-o", trace_prefix,
                bin_path,
            ]
            t0 = time.perf_counter()
            try:
                run_res = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
            except subprocess.TimeoutExpired:
                raise RuntimeError("C program execution timed out (>8 s). Check for infinite loops.")
            wall_ms = (time.perf_counter() - t0) * 1000.0
            stdout_text = run_res.stdout
            stderr_text = run_res.stderr
            raw_procs, used_fork = _parse_strace_dir(trace_prefix, name)
            if not raw_procs:
                notes.append("No traced processes extracted; falling back to wall timing.")
                raw_procs, stdout_text, stderr_text, wall_ms = _run_without_strace(bin_path, name)
        else:
            notes.append("`strace` not found; using wall-clock profiler.")
            raw_procs, stdout_text, stderr_text, wall_ms = _run_without_strace(bin_path, name)
            used_fork = False

        tick_us = _choose_tick_scale_us(raw_procs, tick_scale_ms)
        processes = _quantize_raw_procs(raw_procs, tick_us, inst_mix.total)

        if len(processes) == 1:
            notes.append(
                "Single OS process detected (no fork). Use fork(), Multi-C Workload, "
                "or 'Clone Workload' to see multi-process algorithm differences."
            )

        log.debug(
            "Profiled %d process(es), tick=%.2f ms, compile=%.1f ms, wall=%.1f ms",
            len(processes), tick_us / 1000.0, compile_ms, wall_ms,
        )
        return CProfileReport(
            processes=processes,
            tick_scale_ms=tick_us / 1000.0,
            compile_ms=compile_ms,
            binary_size=bin_size,
            wall_ms=wall_ms,
            stdout_text=stdout_text,
            stderr_text=stderr_text,
            compiler_output=comp_diag,
            inst_mix=inst_mix,
            used_fork=used_fork,
            raw_process_cnt=len(processes),
            notes=notes,
        )


def profile_multi_c_programs(
    programs: List[Tuple[str, int, int, str]],
    opt_level: str = "-O0",
    tick_scale_ms: Optional[float] = None,
) -> CProfileReport:
    """Compile and profile multiple independent C programs into one workload.

    `programs` is a list of `(name, arrival_tick, priority, c_source)`.
    """
    log_sep(f"profile_multi_c_programs  count={len(programs)}  opt={opt_level}")
    if not programs:
        raise ValueError("Add at least one C program to the workload.")

    programs = programs[:MAX_PROC]
    raw_all: List[_RawTraceProc] = []
    arr_over: Dict[int, int] = {}
    prio_over: Dict[int, int] = {}
    inst_counts: List[int] = []

    total_compile_ms = 0.0
    total_bin_size = 0
    total_wall_ms = 0.0
    stdout_chunks: List[str] = []
    stderr_chunks: List[str] = []
    diag_chunks: List[str] = []
    agg_mix = InstructionMix()

    strace = shutil.which("strace")

    with tempfile.TemporaryDirectory(prefix="cpusim_multi_") as tmpdir:
        for idx, (prog_name, arr_tick, prio, source_code) in enumerate(programs):
            sub_dir = os.path.join(tmpdir, f"p{idx}")
            os.makedirs(sub_dir, exist_ok=True)
            try:
                bin_path, c_ms, b_size, diag = compile_c_source(
                    source_code, sub_dir, name=prog_name, opt_level=opt_level
                )
            except CompileError as exc:
                raise CompileError(f"[{prog_name}]\n{exc}") from exc

            total_compile_ms += c_ms
            total_bin_size += b_size
            if diag:
                diag_chunks.append(f"[{prog_name}]\n{diag}")

            mix = analyze_binary_disassembly(bin_path)
            agg_mix.alu += mix.alu
            agg_mix.memory += mix.memory
            agg_mix.branch += mix.branch
            agg_mix.call_sys += mix.call_sys
            agg_mix.other += mix.other
            agg_mix.functions.extend(f"{prog_name}:{fn}" for fn in mix.functions)
            if len(agg_mix.asm_lines) < 220:
                agg_mix.asm_lines.append(f"=== {prog_name} ===")
                agg_mix.asm_lines.extend(mix.asm_lines[:45])
            inst_counts.append(mix.total)

            if strace:
                trace_prefix = os.path.join(sub_dir, "tr")
                cmd = [
                    strace, "-ff", "-ttt", "-T",
                    "-e", "trace=process,write,read,nanosleep,clock_nanosleep,setpriority",
                    "-o", trace_prefix,
                    bin_path,
                ]
                t0 = time.perf_counter()
                try:
                    res = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
                except subprocess.TimeoutExpired:
                    raise RuntimeError(f"[{prog_name}] execution timed out (>8 s).")
                w_ms = (time.perf_counter() - t0) * 1000.0
                total_wall_ms += w_ms
                if res.stdout.strip():
                    stdout_chunks.append(f"[{prog_name}]\n{res.stdout.rstrip()}")
                if res.stderr.strip():
                    stderr_chunks.append(f"[{prog_name}]\n{res.stderr.rstrip()}")

                parsed, _ = _parse_strace_dir(trace_prefix, prog_name)
                if parsed:
                    # Merge into a single BurstProcess representing this program
                    merged_bursts: List[Tuple[str, float]] = []
                    total_sys = 0
                    for rp in parsed:
                        merged_bursts.extend(rp.bursts_us)
                        total_sys += rp.syscall_count
                    raw_all.append(
                        _RawTraceProc(
                            os_pid=parsed[0].os_pid,
                            name=prog_name,
                            arrival_us=0.0,
                            priority=prio,
                            bursts_us=merged_bursts,
                            syscall_count=total_sys,
                        )
                    )
                else:
                    raw_all.append(
                        _RawTraceProc(
                            os_pid=idx + 1,
                            name=prog_name,
                            arrival_us=0.0,
                            priority=prio,
                            bursts_us=[("CPU", max(1000.0, w_ms * 1000.0))],
                        )
                    )
            else:
                raw_sub, out, err, w_ms = _run_without_strace(bin_path, prog_name)
                total_wall_ms += w_ms
                if out.strip():
                    stdout_chunks.append(f"[{prog_name}]\n{out.rstrip()}")
                if err.strip():
                    stderr_chunks.append(f"[{prog_name}]\n{err.rstrip()}")
                raw_all.extend(raw_sub)

            arr_over[idx] = arr_tick
            prio_over[idx] = prio

    tick_us = _choose_tick_scale_us(raw_all, tick_scale_ms)
    processes = _quantize_raw_procs(
        raw_all,
        tick_us,
        agg_mix.total,
        arrival_overrides=arr_over,
        priority_overrides=prio_over,
    )
    for idx, bp in enumerate(processes):
        if idx < len(inst_counts):
            bp.instruction_count = inst_counts[idx]

    return CProfileReport(
        processes=processes,
        tick_scale_ms=tick_us / 1000.0,
        compile_ms=total_compile_ms,
        binary_size=total_bin_size,
        wall_ms=total_wall_ms,
        stdout_text="\n\n".join(stdout_chunks),
        stderr_text="\n\n".join(stderr_chunks),
        compiler_output="\n\n".join(diag_chunks),
        inst_mix=agg_mix,
        used_fork=False,
        raw_process_cnt=len(processes),
        notes=[f"Compiled and profiled {len(processes)} independent C programs on Linux CPU."],
    )

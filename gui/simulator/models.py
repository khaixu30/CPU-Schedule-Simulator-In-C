"""Data models, timeline builders, CPU simulation records, and C program presets."""

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Tuple

Timeline = List[Tuple[int, int, int]]


@dataclass
class Process:
    """Represents a single process and its scheduling metrics."""

    pid:        int
    arrival:    int
    burst:      int
    priority:   int = 0
    completion: int = 0
    turnaround: int = 0
    waiting:    int = 0


@dataclass
class BurstProcess:
    """Process with alternating CPU and I/O bursts plus real C hardware metrics."""

    pid:               int
    name:              str
    arrival:           int
    priority:          int = 0
    bursts:            List[int] = field(default_factory=lambda: [1])
    real_cpu_ms:       float = 0.0
    real_io_ms:        float = 0.0
    real_wall_ms:      float = 0.0
    instruction_count: int = 0
    syscall_count:     int = 0
    completion:        int = 0
    turnaround:        int = 0
    waiting:           int = 0
    response:          int = 0
    total_cpu:         int = 0
    total_io:          int = 0


@dataclass
class CpuTick:
    """Snapshot of the simulated CPU and OS queues at a single clock tick."""

    tick:         int
    state:        str  # "RUN", "IDLE", "CS"
    running_pid:  int
    ready_pids:   List[int]
    blocked_pids: List[int]


@dataclass
class CpuSimResult:
    """Full simulation output for a single algorithm from `core/build/scheduler --cpu-sim`."""

    algo:             str
    processes:        List[BurstProcess]
    makespan:         int
    busy_ticks:       int
    idle_ticks:       int
    cs_ticks:         int
    context_switches: int
    cpu_util:         float
    throughput:       float
    avg_tat:          float
    avg_wt:           float
    avg_rt:           float
    timeline:         List[Tuple[int, int, int, str]]  # (pid, start, end, kind: RUN/CS/IDLE)
    ticks:            List[CpuTick]


@dataclass
class InstructionMix:
    """Static x86-64 instruction breakdown extracted via objdump."""

    alu:       int = 0
    memory:    int = 0
    branch:    int = 0
    call_sys:  int = 0
    other:     int = 0
    functions: List[str] = field(default_factory=list)
    asm_lines: List[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.alu + self.memory + self.branch + self.call_sys + self.other


@dataclass
class CProfileReport:
    """Complete compilation, hardware profile, and extracted OS processes from C source."""

    processes:       List[BurstProcess]
    tick_scale_ms:   float
    compile_ms:      float
    binary_size:     int
    wall_ms:         float
    stdout_text:     str
    stderr_text:     str
    compiler_output: str
    inst_mix:        InstructionMix
    used_fork:       bool
    raw_process_cnt: int
    notes:           List[str] = field(default_factory=list)


def build_segments_from_ticks(ticks: List[CpuTick]) -> List[Tuple[int, int, int, str]]:
    """Merge consecutive identical CPU tick states into (pid, start, end, state) segments."""
    segments: List[Tuple[int, int, int, str]] = []
    for t in ticks:
        if segments:
            prev_pid, prev_s, prev_e, prev_state = segments[-1]
            if prev_pid == t.running_pid and prev_state == t.state and prev_e == t.tick:
                segments[-1] = (prev_pid, prev_s, t.tick + 1, prev_state)
                continue
        segments.append((t.running_pid, t.tick, t.tick + 1, t.state))
    return segments


def _append_segment(timeline: Timeline, pid: int, start: int, end: int) -> None:
    """Add a (pid, start, end) block, merging it with the previous block if contiguous."""
    if timeline and timeline[-1][0] == pid and timeline[-1][2] == start:
        timeline[-1] = (pid, timeline[-1][1], end)
    else:
        timeline.append((pid, start, end))


def _build_srtf(procs: List[Process]) -> Timeline:
    """Preemptive SRTF: mirrors core/src/srtf.c (1 time unit per step)."""
    rem = [p.burst for p in procs]
    t = 0
    done = 0
    timeline: Timeline = []

    while done < len(procs):
        avail = [i for i, p in enumerate(procs) if p.arrival <= t and rem[i] > 0]
        if not avail:
            t = min(p.arrival for i, p in enumerate(procs) if rem[i] > 0)
            continue

        best = min(
            avail,
            key=lambda i: (rem[i], procs[i].priority, procs[i].pid),
        )
        _append_segment(timeline, procs[best].pid, t, t + 1)
        rem[best] -= 1
        t += 1
        if rem[best] == 0:
            done += 1

    return timeline


def _build_round_robin(procs: List[Process], quantum: int) -> Timeline:
    """Round Robin: mirrors core/src/round_robin.c."""
    if quantum <= 0:
        quantum = 1

    n = len(procs)
    order = sorted(
        range(n),
        key=lambda i: (procs[i].arrival, procs[i].priority, procs[i].pid),
    )
    rem = [p.burst for p in procs]
    queue: Deque[int] = deque()
    nxt = 0
    t = 0
    done = 0
    timeline: Timeline = []

    while done < n:
        while nxt < n and procs[order[nxt]].arrival <= t:
            queue.append(order[nxt])
            nxt += 1

        if not queue:
            t = procs[order[nxt]].arrival
            continue

        cur = queue.popleft()
        run = min(rem[cur], quantum)
        _append_segment(timeline, procs[cur].pid, t, t + run)
        rem[cur] -= run
        t += run

        while nxt < n and procs[order[nxt]].arrival <= t:
            queue.append(order[nxt])
            nxt += 1

        if rem[cur] == 0:
            done += 1
        else:
            queue.append(cur)

    return timeline


def build_timeline(
    algo: str,
    procs: List[Process],
    quantum: int = 2,
) -> Timeline:
    """Build execution timeline intervals as (pid, start, end) matching the C engine."""
    if not procs:
        return []

    if algo == "SRTF":
        return _build_srtf(procs)

    if algo == "RR":
        return _build_round_robin(procs, quantum)

    if algo == "SJF":
        rem = [p.burst for p in procs]
        t = 0
        done = 0
        timeline: Timeline = []

        while done < len(procs):
            avail = [i for i, p in enumerate(procs) if p.arrival <= t and rem[i] > 0]
            if not avail:
                t = min(p.arrival for i, p in enumerate(procs) if rem[i] > 0)
                continue

            best_idx = min(
                avail,
                key=lambda i: (procs[i].burst, procs[i].priority, procs[i].pid),
            )
            chosen = procs[best_idx]
            if t < chosen.arrival:
                t = chosen.arrival
            timeline.append((chosen.pid, t, t + chosen.burst))
            t += chosen.burst
            rem[best_idx] = 0
            done += 1

        return timeline

    if algo == "PRIORITY":
        ordered = sorted(procs, key=lambda p: (p.priority, p.arrival, p.pid))
    else:
        ordered = sorted(procs, key=lambda p: (p.arrival, p.priority))

    timeline = []
    t = 0
    for p in ordered:
        if t < p.arrival:
            t = p.arrival
        timeline.append((p.pid, t, t + p.burst))
        t += p.burst
    return timeline


# ─── Built-in Real C Program Presets ─────────────────────────────────
C_PRESETS: Dict[str, str] = {
    "Convoy Effect (fork)": """#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/wait.h>
#include <sys/resource.h>

/* Classic OS Convoy Effect:
 * Process 1 arrives first with a heavy CPU-bound prime sieve (~50ms).
 * Processes 2..5 arrive shortly after with quick interactive jobs.
 */
static long count_primes(int limit) {
    long count = 0;
    for (int n = 2; n < limit; n++) {
        int prime = 1;
        for (int d = 2; d * d <= n; d++) {
            if (n % d == 0) { prime = 0; break; }
        }
        count += prime;
    }
    return count;
}

int main(void) {
    struct { int prio; int limit; int delay_us; const char *tag; } jobs[] = {
        { 4, 160000,    0, "HeavyPrime" },
        { 1,  22000, 3000, "InteractiveA" },
        { 2,  18000, 3000, "InteractiveB" },
        { 0,  28000, 3000, "CriticalTask" },
        { 3,  15000, 3000, "QuickProbe" }
    };
    int n = (int)(sizeof(jobs) / sizeof(jobs[0]));

    for (int i = 0; i < n; i++) {
        if (jobs[i].delay_us > 0) usleep(jobs[i].delay_us);
        if (fork() == 0) {
            setpriority(PRIO_PROCESS, 0, jobs[i].prio);
            long res = count_primes(jobs[i].limit);
            printf("[P%d:%s] prio=%d primes=%ld\\n", i + 1, jobs[i].tag, jobs[i].prio, res);
            return 0;
        }
    }
    while (wait(NULL) > 0);
    return 0;
}
""",
    "CPU vs I/O Mix (fork)": """#include <stdio.h>
#include <unistd.h>
#include <sys/wait.h>
#include <sys/resource.h>

/* Real CPU-bound vs I/O-bound multi-burst workload:
 * Children interleave heavy ALU loops with usleep() I/O waits.
 */
static long spin_alu(long iters) {
    volatile long acc = 1;
    for (long i = 1; i <= iters; i++) {
        acc = (acc * 3 + i) ^ (acc >> 2);
    }
    return acc;
}

int main(void) {
    if (fork() == 0) {
        setpriority(PRIO_PROCESS, 0, 2);
        long a = spin_alu(14000000L);
        printf("[CPU-Bound] phase1=%ld\\n", a);
        long b = spin_alu(10000000L);
        printf("[CPU-Bound] phase2=%ld\\n", b);
        return 0;
    }
    usleep(2000);
    if (fork() == 0) {
        setpriority(PRIO_PROCESS, 0, 0);
        long a = spin_alu(3500000L);
        usleep(12000); /* Simulated Disk / Network I/O */
        long b = spin_alu(3500000L);
        printf("[IO-Interactive] res=%ld\\n", a + b);
        return 0;
    }
    usleep(2000);
    if (fork() == 0) {
        setpriority(PRIO_PROCESS, 0, 1);
        long a = spin_alu(2500000L);
        usleep(8000);
        long b = spin_alu(2500000L);
        usleep(8000);
        long c = spin_alu(2000000L);
        printf("[SensorLoop] res=%ld\\n", a + b + c);
        return 0;
    }
    usleep(2000);
    if (fork() == 0) {
        setpriority(PRIO_PROCESS, 0, 3);
        long a = spin_alu(7000000L);
        printf("[BatchJob] res=%ld\\n", a);
        return 0;
    }
    while (wait(NULL) > 0);
    return 0;
}
""",
    "Matrix & Sort (fork)": """#include <stdio.h>
#include <unistd.h>
#include <sys/wait.h>
#include <sys/resource.h>

/* Diverse real C kernels: Matrix Multiply, Insertion Sort, Fibonacci, Checksum */
static long mat_mul(int N) {
    int A[48][48], B[48][48];
    long sum = 0;
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) { A[i][j] = i + j; B[i][j] = i ^ j; }
    for (int r = 0; r < 18; r++)
        for (int i = 0; i < N; i++)
            for (int j = 0; j < N; j++) {
                long acc = 0;
                for (int k = 0; k < N; k++) acc += A[i][k] * B[k][j];
                sum += acc;
            }
    return sum;
}

static long insertion_sort_bench(int len) {
    int arr[2400];
    for (int r = 0; r < 12; r++) {
        for (int i = 0; i < len; i++) arr[i] = len - i;
        for (int i = 1; i < len; i++) {
            int key = arr[i], j = i - 1;
            while (j >= 0 && arr[j] > key) { arr[j + 1] = arr[j]; j--; }
            arr[j + 1] = key;
        }
    }
    return arr[0] + arr[len - 1];
}

int main(void) {
    if (fork() == 0) {
        setpriority(PRIO_PROCESS, 0, 3);
        printf("[Matrix48] sum=%ld\\n", mat_mul(48));
        return 0;
    }
    usleep(2000);
    if (fork() == 0) {
        setpriority(PRIO_PROCESS, 0, 1);
        printf("[Sort2400] edge=%ld\\n", insertion_sort_bench(2400));
        return 0;
    }
    usleep(3000);
    if (fork() == 0) {
        setpriority(PRIO_PROCESS, 0, 0);
        volatile long f0 = 0, f1 = 1;
        for (long i = 0; i < 6000000L; i++) {
            long nxt = (f0 + f1) % 1000000007L;
            f0 = f1; f1 = nxt;
        }
        printf("[FibMod] val=%ld\\n", f1);
        return 0;
    }
    while (wait(NULL) > 0);
    return 0;
}
""",
    "Single C Program": """#include <stdio.h>
#include <unistd.h>

/* Standard single-process C program.
 * The simulator compiles it with gcc, disassembles its x86-64 instructions,
 * profiles real CPU + I/O bursts, and optionally clones it into tasks!
 */
long compute_checksum(int rounds) {
    volatile long acc = 0x12345678L;
    for (int r = 0; r < rounds; r++) {
        for (int i = 1; i <= 500000; i++) {
            acc = (acc ^ (i * 2654435761L)) + (acc >> 3);
        }
    }
    return acc;
}

int main(void) {
    printf("Phase 1: Starting CPU checksum...\\n");
    long c1 = compute_checksum(12);
    printf("Phase 2: Performing simulated I/O wait...\\n");
    usleep(12000);
    long c2 = compute_checksum(8);
    printf("Done! c1=%ld c2=%ld\\n", c1, c2);
    return 0;
}
""",
}

MULTI_C_PRESETS: List[Tuple[str, int, int, str]] = [
    (
        "prime_sieve.c",
        0,
        3,
        """#include <stdio.h>
int main(void) {
    long cnt = 0;
    for (int n = 2; n < 140000; n++) {
        int ok = 1;
        for (int d = 2; d * d <= n; d++) {
            if (n % d == 0) { ok = 0; break; }
        }
        cnt += ok;
    }
    printf("Primes found: %ld\\n", cnt);
    return 0;
}
""",
    ),
    (
        "io_sensor.c",
        1,
        0,
        """#include <stdio.h>
#include <unistd.h>
int main(void) {
    volatile long acc = 0;
    for (long i = 0; i < 2000000L; i++) acc += i;
    usleep(10000);
    for (long i = 0; i < 2000000L; i++) acc ^= i;
    printf("Sensor calibrated: %ld\\n", acc);
    return 0;
}
""",
    ),
    (
        "bubble_sort.c",
        2,
        2,
        """#include <stdio.h>
int main(void) {
    int a[2200];
    for (int i = 0; i < 2200; i++) a[i] = 2200 - i;
    for (int i = 0; i < 2200; i++)
        for (int j = 0; j < 2199 - i; j++)
            if (a[j] > a[j + 1]) { int t = a[j]; a[j] = a[j + 1]; a[j + 1] = t; }
    printf("Sorted[0]=%d\\n", a[0]);
    return 0;
}
""",
    ),
    (
        "quick_hash.c",
        3,
        1,
        """#include <stdio.h>
int main(void) {
    volatile unsigned long h = 5381;
    for (long i = 0; i < 3000000L; i++) h = ((h << 5) + h) + (unsigned long)i;
    printf("Hash=%lu\\n", h);
    return 0;
}
""",
    ),
]

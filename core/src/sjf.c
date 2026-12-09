#include "algorithms.h"

#include <limits.h>
#include <stdbool.h>
#include <stddef.h>

/**
 * Returns true if `cand` should be selected before the current `best` process
 * under SJF rules: shorter burst, then lower priority value, then lower PID.
 */
static bool is_better_sjf_candidate(const Process *cand, const Process *best, int32_t best_burst) {
    if (cand->burst < best_burst) {
        return true;
    }
    if (cand->burst > best_burst) {
        return false;
    }
    if (best == NULL) {
        return true;
    }
    if (cand->priority != best->priority) {
        return cand->priority < best->priority;
    }
    return cand->pid < best->pid;
}

/**
 * Finds the earliest arrival time among incomplete processes when the CPU is idle.
 */
static int32_t find_next_arrival(const Process procs[], int32_t n_proc) {
    int32_t earliest = INT32_MAX;

    for (int32_t i = 0; i < n_proc; i++) {
        if (procs[i].remaining != 0 && procs[i].arrival < earliest) {
            earliest = procs[i].arrival;
        }
    }
    return earliest;
}

void run_sjf(Process procs[], int32_t n_proc) {
    for (int32_t i = 0; i < n_proc; i++) {
        procs[i].remaining = procs[i].burst;
    }

    int32_t current_time = 0;
    int32_t completed = 0;

    while (completed < n_proc) {
        int32_t best_idx = -1;
        int32_t best_burst = INT32_MAX;

        for (int32_t i = 0; i < n_proc; i++) {
            if (procs[i].remaining == 0 || procs[i].arrival > current_time) {
                continue;
            }
            const Process *best_proc = (best_idx == -1) ? NULL : &procs[best_idx];
            if (is_better_sjf_candidate(&procs[i], best_proc, best_burst)) {
                best_burst = procs[i].burst;
                best_idx = i;
            }
        }

        if (best_idx == -1) {
            int32_t next_arrival = find_next_arrival(procs, n_proc);
            if (next_arrival == INT32_MAX) {
                break;
            }
            current_time = next_arrival;
            continue;
        }

        if (current_time < procs[best_idx].arrival) {
            current_time = procs[best_idx].arrival;
        }
        current_time += procs[best_idx].burst;
        procs[best_idx].completion = current_time;
        procs[best_idx].remaining = 0;
        completed++;
    }
}

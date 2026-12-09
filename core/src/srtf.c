#include "algorithms.h"

/**
 * Returns non-zero if process `a` is a better choice than `b` for SRTF:
 * smaller remaining time, then lower priority value, then lower PID.
 */
static int srtf_better(const Process *a, const Process *b)
{
    if (a->remaining != b->remaining) return a->remaining < b->remaining;
    if (a->priority  != b->priority)  return a->priority  < b->priority;
    return a->pid < b->pid;
}

void run_srtf(Process procs[], int32_t n_proc)
{
    int32_t i;
    int32_t done = 0;
    int32_t time = 0;

    if (n_proc <= 0) return;

    /* Initialise remaining time for every process. */
    for (i = 0; i < n_proc; i++) {
        procs[i].remaining  = procs[i].burst;
        procs[i].completion = 0;
        if (procs[i].remaining <= 0) {
            /* Zero-length jobs finish the moment they arrive. */
            procs[i].completion = procs[i].arrival;
            done++;
        }
    }

    while (done < n_proc) {
        int32_t best = -1;

        /* Pick the arrived, incomplete process with the shortest remaining time. */
        for (i = 0; i < n_proc; i++) {
            if (procs[i].remaining > 0 && procs[i].arrival <= time) {
                if (best < 0 || srtf_better(&procs[i], &procs[best])) {
                    best = i;
                }
            }
        }

        if (best < 0) {
            /* CPU idle: jump to the next arrival time. */
            int32_t next = -1;
            for (i = 0; i < n_proc; i++) {
                if (procs[i].remaining > 0) {
                    if (next < 0 || procs[i].arrival < next) {
                        next = procs[i].arrival;
                    }
                }
            }
            time = next;
            continue;
        }

        /* Run the chosen process for one time unit (allows preemption). */
        procs[best].remaining--;
        time++;

        if (procs[best].remaining == 0) {
            procs[best].completion = time;
            done++;
        }
    }
}

#include "algorithms.h"

/**
 * FCFS ordering: earlier arrival first; tie-break by lower priority value.
 */
static int compare_fcfs(const Process *a, const Process *b) {
    if (a->arrival != b->arrival) {
        return (a->arrival > b->arrival) ? 1 : -1;
    }
    if (a->priority != b->priority) {
        return (a->priority > b->priority) ? 1 : -1;
    }
    return 0;
}

void run_fcfs(Process procs[], int32_t n_proc) {
    sort_processes(procs, n_proc, compare_fcfs);
    simulate_ordered(procs, n_proc);
}

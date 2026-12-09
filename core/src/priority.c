#include "algorithms.h"

/**
 * Priority ordering: lower priority value first; tie-break by earlier arrival,
 * then lower PID.
 */
static int compare_priority(const Process *a, const Process *b) {
    if (a->priority != b->priority) {
        return (a->priority > b->priority) ? 1 : -1;
    }
    if (a->arrival != b->arrival) {
        return (a->arrival > b->arrival) ? 1 : -1;
    }
    if (a->pid != b->pid) {
        return (a->pid > b->pid) ? 1 : -1;
    }
    return 0;
}

void run_priority(Process procs[], int32_t n_proc) {
    sort_processes(procs, n_proc, compare_priority);
    simulate_ordered(procs, n_proc);
}

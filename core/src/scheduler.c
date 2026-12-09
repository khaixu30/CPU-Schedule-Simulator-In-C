#include "scheduler.h"

void swap_process(Process *a, Process *b) {
    Process tmp = *a;
    *a = *b;
    *b = tmp;
}

void sort_processes(Process procs[], int32_t n_proc, ProcessCompareFn cmp) {
    for (int32_t pass = 0; pass < n_proc - 1; pass++) {
        for (int32_t i = 0; i < n_proc - 1; i++) {
            if (cmp(&procs[i], &procs[i + 1]) > 0) {
                swap_process(&procs[i], &procs[i + 1]);
            }
        }
    }
}

void simulate_ordered(Process procs[], int32_t n_proc) {
    int32_t current_time = 0;

    for (int32_t i = 0; i < n_proc; i++) {
        if (current_time < procs[i].arrival) {
            current_time = procs[i].arrival;
        }
        current_time += procs[i].burst;
        procs[i].completion = current_time;
    }
}

void compute_stats(Process procs[], int32_t n_proc) {
    for (int32_t i = 0; i < n_proc; i++) {
        procs[i].turnaround = procs[i].completion - procs[i].arrival;
        procs[i].waiting = procs[i].turnaround - procs[i].burst;
    }
}

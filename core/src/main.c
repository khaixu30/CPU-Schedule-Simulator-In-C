#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "algorithms.h"
#include "cpu_sim.h"
#include "io.h"
#include "scheduler.h"

/* Used if the GUI sends no (or an invalid) quantum for Round Robin. */
#define DEFAULT_QUANTUM 2

int main(int argc, char *argv[]) {
    if (argc > 1 && strcmp(argv[1], "--cpu-sim") == 0) {
        return cpu_sim_main();
    }

    Process procs[MAX_PROC] = {0};
    int32_t algo = io_read_int_line();
    int32_t n_proc = io_read_int_line();
    int32_t quantum = DEFAULT_QUANTUM;

    if (n_proc > MAX_PROC) {
        fprintf(stderr, "Error: number of processes (%d) exceeds MAX_PROC (%d).\n",
                n_proc, MAX_PROC);
        return EXIT_FAILURE;
    }

    if (n_proc < 0) {
        n_proc = 0;
    }

    for (int32_t i = 0; i < n_proc; i++) {
        procs[i].pid      = io_read_int_line();
        procs[i].arrival  = io_read_int_line();
        procs[i].burst    = io_read_int_line();
        procs[i].priority = io_read_int_line();
    }

    /* Round Robin: one extra line (time quantum) follows the process list. */
    if (algo == ALGO_ROUND_ROBIN) {
        quantum = io_read_int_line();
        if (quantum <= 0) {
            quantum = DEFAULT_QUANTUM;
        }
    }

    switch (algo) {
        case ALGO_SJF:
            run_sjf(procs, n_proc);
            break;
        case ALGO_PRIORITY:
            run_priority(procs, n_proc);
            break;
        case ALGO_SRTF:
            run_srtf(procs, n_proc);
            break;
        case ALGO_ROUND_ROBIN:
            run_round_robin(procs, n_proc, quantum);
            break;
        case ALGO_FCFS:
        default:
            run_fcfs(procs, n_proc);
            break;
    }

    compute_stats(procs, n_proc);
    io_print_results(procs, n_proc);

    return EXIT_SUCCESS;
}

#ifndef CPU_SIM_H
#define CPU_SIM_H

#include <stdint.h>
#include "scheduler.h"

#define MAX_BURSTS 32
#define MAX_SIM_TICKS 5000

/**
 * Process representation with alternating CPU and I/O bursts:
 * bursts[0] = CPU, bursts[1] = I/O, bursts[2] = CPU, ...
 */
typedef struct {
    int32_t pid;
    int32_t arrival;
    int32_t priority;
    int32_t n_bursts;
    int32_t bursts[MAX_BURSTS];

    /* Runtime state */
    int32_t burst_idx;
    int32_t rem_in_burst;
    int32_t state;       /* 0=NEW, 1=READY, 2=RUNNING, 3=BLOCKED, 4=DONE */

    /* Metrics */
    int32_t first_run;   /* -1 until first CPU tick */
    int32_t completion;
    int32_t turnaround;
    int32_t waiting;
    int32_t response;
    int32_t total_cpu;
    int32_t total_io;
} SimBurstProcess;

/**
 * Entry point for `--cpu-sim` mode reading multi-burst processes from stdin
 * and printing PROC, SUMMARY, TRACE, and DONE lines to stdout.
 */
int cpu_sim_main(void);

#endif /* CPU_SIM_H */

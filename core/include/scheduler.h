#ifndef SCHEDULER_H
#define SCHEDULER_H

#include <stdint.h>

/** Maximum number of processes supported by the simulator. */
#define MAX_PROC 20

/**
 * Scheduling algorithm identifiers matching the stdin protocol.
 */
typedef enum {
    ALGO_FCFS        = 1,
    ALGO_SJF         = 2,
    ALGO_PRIORITY    = 3,
    ALGO_SRTF        = 4,
    ALGO_ROUND_ROBIN = 5
} AlgorithmType;

/**
 * Represents a single process and its scheduling metrics.
 */
typedef struct {
    int32_t pid;        /* Process ID */
    int32_t arrival;    /* Arrival time */
    int32_t burst;      /* CPU burst time */
    int32_t priority;   /* Priority (lower value = higher priority) */
    int32_t completion; /* Completion time */
    int32_t turnaround; /* Turnaround time (completion - arrival) */
    int32_t waiting;    /* Waiting time (turnaround - burst) */
    int32_t remaining;  /* Remaining burst time (used by SJF, SRTF, Round Robin) */
} Process;

/**
 * Comparator returning > 0 when process `a` should be placed after `b`.
 */
typedef int (*ProcessCompareFn)(const Process *a, const Process *b);

/**
 * Swaps two Process entries in place.
 */
void swap_process(Process *a, Process *b);

/**
 * Stably sorts processes in place using the supplied comparator.
 */
void sort_processes(Process procs[], int32_t n_proc, ProcessCompareFn cmp);

/**
 * Simulates non-preemptive sequential execution over an already ordered
 * process array and populates each process's completion time.
 */
void simulate_ordered(Process procs[], int32_t n_proc);

/**
 * Computes turnaround and waiting times for all processes from completion times.
 */
void compute_stats(Process procs[], int32_t n_proc);

#endif /* SCHEDULER_H */

#ifndef ALGORITHMS_H
#define ALGORITHMS_H

#include "scheduler.h"

/**
 * Runs First-Come, First-Served (FCFS) scheduling.
 * Sorts processes by arrival time ascending (tie-break: priority ascending),
 * then simulates non-preemptive execution and fills completion times.
 */
void run_fcfs(Process procs[], int32_t n_proc);

/**
 * Runs non-preemptive Shortest Job First (SJF) scheduling.
 * Selects the arrived incomplete process with the shortest burst time
 * (tie-break: priority ascending, then PID ascending) and fills completion times.
 */
void run_sjf(Process procs[], int32_t n_proc);

/**
 * Runs non-preemptive Priority scheduling.
 * Sorts processes by priority ascending (tie-break: arrival ascending,
 * then PID ascending) and fills completion times.
 */
void run_priority(Process procs[], int32_t n_proc);

/**
 * Runs preemptive Shortest Remaining Time First (SRTF) scheduling.
 * At every time unit, selects the arrived incomplete process with the smallest
 * remaining time (tie-break: priority ascending, then PID ascending),
 * preempting the running process if necessary, and fills completion times.
 */
void run_srtf(Process procs[], int32_t n_proc);

/**
 * Runs preemptive Round Robin (RR) scheduling with a fixed time quantum.
 * Processes enter the ready queue in arrival order (tie-break: priority
 * ascending, then PID ascending). Each process runs for at most `quantum`
 * time units before being moved to the back of the queue. Processes that
 * arrive during a time slice are queued before the preempted process.
 * Fills completion times. A quantum <= 0 is treated as 1.
 */
void run_round_robin(Process procs[], int32_t n_proc, int32_t quantum);

#endif /* ALGORITHMS_H */

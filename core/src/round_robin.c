#include "algorithms.h"

/* Circular queue capacity: each process is in the queue at most once. */
#define RR_QUEUE_CAP (MAX_PROC + 1)

/**
 * Returns non-zero if process `a` should be admitted before `b`:
 * earlier arrival, then lower priority value, then lower PID.
 */
static int rr_arrives_before(const Process *a, const Process *b)
{
    if (a->arrival  != b->arrival)  return a->arrival  < b->arrival;
    if (a->priority != b->priority) return a->priority < b->priority;
    return a->pid < b->pid;
}

void run_round_robin(Process procs[], int32_t n_proc, int32_t quantum)
{
    int32_t order[MAX_PROC];           /* process indices sorted by arrival */
    int32_t queue[RR_QUEUE_CAP];
    int32_t head = 0, tail = 0, count = 0;
    int32_t next = 0;                  /* next entry of order[] to admit */
    int32_t done = 0;
    int32_t time = 0;
    int32_t i, j;

    if (n_proc <= 0) return;
    if (n_proc > MAX_PROC) n_proc = MAX_PROC;
    if (quantum <= 0) quantum = 1;

    /* Initialise state and build the arrival order (stable insertion sort). */
    for (i = 0; i < n_proc; i++) {
        procs[i].remaining  = procs[i].burst;
        procs[i].completion = 0;
        if (procs[i].remaining <= 0) {
            procs[i].completion = procs[i].arrival;
            done++;
        }
        order[i] = i;
    }
    for (i = 1; i < n_proc; i++) {
        int32_t key = order[i];
        j = i - 1;
        while (j >= 0 && rr_arrives_before(&procs[key], &procs[order[j]])) {
            order[j + 1] = order[j];
            j--;
        }
        order[j + 1] = key;
    }

    while (done < n_proc) {
        int32_t cur, run;

        /* Admit every process that has arrived by the current time. */
        while (next < n_proc && procs[order[next]].arrival <= time) {
            if (procs[order[next]].remaining > 0) {
                queue[tail] = order[next];
                tail = (tail + 1) % RR_QUEUE_CAP;
                count++;
            }
            next++;
        }

        if (count == 0) {
            /* CPU idle: jump to the next arrival. */
            if (next < n_proc) {
                time = procs[order[next]].arrival;
            }
            continue;
        }

        /* Dequeue and run for one quantum (or less if it finishes). */
        cur  = queue[head];
        head = (head + 1) % RR_QUEUE_CAP;
        count--;

        run = (procs[cur].remaining < quantum) ? procs[cur].remaining : quantum;
        procs[cur].remaining -= run;
        time += run;

        /* Processes arriving during this slice go in before the preempted one. */
        while (next < n_proc && procs[order[next]].arrival <= time) {
            if (procs[order[next]].remaining > 0) {
                queue[tail] = order[next];
                tail = (tail + 1) % RR_QUEUE_CAP;
                count++;
            }
            next++;
        }

        if (procs[cur].remaining == 0) {
            procs[cur].completion = time;
            done++;
        } else {
            queue[tail] = cur;
            tail = (tail + 1) % RR_QUEUE_CAP;
            count++;
        }
    }
}

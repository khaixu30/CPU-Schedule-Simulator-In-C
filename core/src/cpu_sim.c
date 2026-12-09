#include "cpu_sim.h"

#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>

enum {
    PROC_NEW     = 0,
    PROC_READY   = 1,
    PROC_RUNNING = 2,
    PROC_BLOCKED = 3,
    PROC_DONE    = 4
};

static int compare_admit_order(const SimBurstProcess *a, const SimBurstProcess *b) {
    if (a->arrival != b->arrival) {
        return (a->arrival > b->arrival) ? 1 : -1;
    }
    if (a->priority != b->priority) {
        return (a->priority > b->priority) ? 1 : -1;
    }
    if (a->pid != b->pid) {
        return (a->pid > b->pid) ? 1 : -1;
    }
    return 0;
}

static bool is_better_sjf_or_srtf(const SimBurstProcess *cand, const SimBurstProcess *best) {
    if (cand->rem_in_burst != best->rem_in_burst) {
        return cand->rem_in_burst < best->rem_in_burst;
    }
    if (cand->priority != best->priority) {
        return cand->priority < best->priority;
    }
    return cand->pid < best->pid;
}

static bool is_better_priority(const SimBurstProcess *cand, const SimBurstProcess *best) {
    if (cand->priority != best->priority) {
        return cand->priority < best->priority;
    }
    if (cand->arrival != best->arrival) {
        return cand->arrival < best->arrival;
    }
    return cand->pid < best->pid;
}

static void remove_ready_at(int32_t ready_q[], int32_t *ready_len, int32_t pos) {
    for (int32_t i = pos; i < *ready_len - 1; i++) {
        ready_q[i] = ready_q[i + 1];
    }
    (*ready_len)--;
}

static void print_pid_csv(const SimBurstProcess procs[], const int32_t list[], int32_t len) {
    if (len <= 0) {
        printf("-");
        return;
    }
    for (int32_t i = 0; i < len; i++) {
        if (i > 0) {
            printf(",");
        }
        printf("%d", procs[list[i]].pid);
    }
}

static int32_t pick_from_ready(
    int32_t algo,
    const SimBurstProcess procs[],
    const int32_t ready_q[],
    int32_t ready_len
) {
    if (ready_len <= 0) {
        return -1;
    }
    if (algo == ALGO_FCFS || algo == ALGO_ROUND_ROBIN) {
        return 0; /* queue head */
    }
    int32_t best_pos = 0;
    for (int32_t pos = 1; pos < ready_len; pos++) {
        const SimBurstProcess *cand = &procs[ready_q[pos]];
        const SimBurstProcess *best = &procs[ready_q[best_pos]];
        if (algo == ALGO_PRIORITY) {
            if (is_better_priority(cand, best)) {
                best_pos = pos;
            }
        } else { /* ALGO_SJF or ALGO_SRTF */
            if (is_better_sjf_or_srtf(cand, best)) {
                best_pos = pos;
            }
        }
    }
    return best_pos;
}

int cpu_sim_main(void) {
    int32_t algo = 1;
    int32_t n_proc = 0;
    int32_t quantum = 2;
    int32_t cs_cost = 0;

    if (scanf("%d %d %d %d", &algo, &n_proc, &quantum, &cs_cost) != 4) {
        fprintf(stderr, "Error: invalid cpu-sim header on stdin.\n");
        return EXIT_FAILURE;
    }
    if (n_proc < 0) n_proc = 0;
    if (n_proc > MAX_PROC) {
        fprintf(stderr, "Error: number of processes (%d) exceeds MAX_PROC (%d).\n",
                n_proc, MAX_PROC);
        return EXIT_FAILURE;
    }
    if (quantum <= 0) quantum = 1;
    if (cs_cost < 0) cs_cost = 0;

    SimBurstProcess procs[MAX_PROC] = {0};
    for (int32_t i = 0; i < n_proc; i++) {
        if (scanf("%d %d %d %d",
                  &procs[i].pid,
                  &procs[i].arrival,
                  &procs[i].priority,
                  &procs[i].n_bursts) != 4) {
            fprintf(stderr, "Error: invalid process header at index %d.\n", i);
            return EXIT_FAILURE;
        }
        if (procs[i].arrival < 0) procs[i].arrival = 0;
        if (procs[i].n_bursts < 1) procs[i].n_bursts = 1;
        if (procs[i].n_bursts > MAX_BURSTS) procs[i].n_bursts = MAX_BURSTS;

        for (int32_t b = 0; b < procs[i].n_bursts; b++) {
            int32_t val = 0;
            if (scanf("%d", &val) != 1) {
                fprintf(stderr, "Error: missing burst %d for pid %d.\n", b, procs[i].pid);
                return EXIT_FAILURE;
            }
            if (val < 0) val = 0;
            procs[i].bursts[b] = val;
            if (b % 2 == 0) {
                procs[i].total_cpu += val;
            } else {
                procs[i].total_io += val;
            }
        }
        procs[i].burst_idx = 0;
        procs[i].rem_in_burst = procs[i].bursts[0];
        procs[i].state = PROC_NEW;
        procs[i].first_run = -1;
    }

    int32_t ready_q[MAX_PROC];
    int32_t ready_len = 0;
    int32_t unblocked_flag[MAX_PROC] = {0};

    int32_t running_idx = -1;
    int32_t pending_idx = -1;
    int32_t cs_rem = 0;
    int32_t quantum_rem = quantum;
    int32_t rr_preempt_idx = -1;
    int32_t last_cpu_pid = -1;

    int32_t done_count = 0;
    int32_t tick = 0;
    int32_t busy_ticks = 0;
    int32_t idle_ticks = 0;
    int32_t cs_ticks = 0;
    int32_t context_switches = 0;

    /* Handle zero-CPU-burst processes immediately if any exist */
    for (int32_t i = 0; i < n_proc; i++) {
        while (procs[i].burst_idx < procs[i].n_bursts &&
               procs[i].bursts[procs[i].burst_idx] == 0) {
            procs[i].burst_idx++;
        }
        if (procs[i].burst_idx >= procs[i].n_bursts) {
            procs[i].state = PROC_DONE;
            procs[i].completion = procs[i].arrival;
            procs[i].first_run = procs[i].arrival;
            done_count++;
        } else {
            procs[i].rem_in_burst = procs[i].bursts[procs[i].burst_idx];
        }
    }

    /* Heap/stack buffer for trace lines so PROC and SUMMARY print first */
    typedef struct {
        int32_t tick;
        int32_t kind; /* 0=IDLE, 1=RUN, 2=CS */
        int32_t pid;
        int32_t ready[MAX_PROC];
        int32_t r_len;
        int32_t blocked[MAX_PROC];
        int32_t b_len;
    } TraceRec;

    TraceRec *traces = calloc((size_t)MAX_SIM_TICKS, sizeof(TraceRec));
    int32_t trace_count = 0;

    while (done_count < n_proc && tick < MAX_SIM_TICKS) {
        /* 1. Admit NEW arrivals and I/O unblocks for this tick in deterministic order */
        int32_t batch[MAX_PROC];
        int32_t batch_len = 0;

        for (int32_t i = 0; i < n_proc; i++) {
            if (procs[i].state == PROC_NEW && procs[i].arrival <= tick) {
                batch[batch_len++] = i;
            } else if (unblocked_flag[i]) {
                unblocked_flag[i] = 0;
                batch[batch_len++] = i;
            }
        }

        for (int32_t a = 0; a < batch_len - 1; a++) {
            for (int32_t b = 0; b < batch_len - 1 - a; b++) {
                if (compare_admit_order(&procs[batch[b]], &procs[batch[b + 1]]) > 0) {
                    int32_t tmp = batch[b];
                    batch[b] = batch[b + 1];
                    batch[b + 1] = tmp;
                }
            }
        }

        for (int32_t i = 0; i < batch_len; i++) {
            int32_t idx = batch[i];
            procs[idx].state = PROC_READY;
            ready_q[ready_len++] = idx;
        }

        /* 2. Re-queue RR process preempted at end of previous tick AFTER new arrivals */
        if (rr_preempt_idx != -1) {
            procs[rr_preempt_idx].state = PROC_READY;
            ready_q[ready_len++] = rr_preempt_idx;
            rr_preempt_idx = -1;
        }

        /* 3. Snapshot processes currently blocked at start of this tick */
        bool was_blocked[MAX_PROC] = {false};
        int32_t blocked_list[MAX_PROC];
        int32_t blocked_len = 0;
        for (int32_t i = 0; i < n_proc; i++) {
            if (procs[i].state == PROC_BLOCKED) {
                was_blocked[i] = true;
                blocked_list[blocked_len++] = i;
            }
        }

        /* 4. Preemption check for SRTF (when not currently in a context switch) */
        if (algo == ALGO_SRTF && cs_rem == 0 && running_idx != -1 && ready_len > 0) {
            int32_t best_pos = pick_from_ready(algo, procs, ready_q, ready_len);
            int32_t best_idx = ready_q[best_pos];
            if (is_better_sjf_or_srtf(&procs[best_idx], &procs[running_idx])) {
                int32_t preempted = running_idx;
                procs[preempted].state = PROC_READY;
                running_idx = -1;
                remove_ready_at(ready_q, &ready_len, best_pos);
                ready_q[ready_len++] = preempted;

                if (last_cpu_pid != -1 && last_cpu_pid != procs[best_idx].pid) {
                    context_switches++;
                    if (cs_cost > 0) {
                        pending_idx = best_idx;
                        cs_rem = cs_cost;
                    } else {
                        running_idx = best_idx;
                        procs[running_idx].state = PROC_RUNNING;
                        quantum_rem = quantum;
                    }
                } else {
                    running_idx = best_idx;
                    procs[running_idx].state = PROC_RUNNING;
                    quantum_rem = quantum;
                }
            }
        }

        /* 5. Dispatch if CPU is idle and not in context switch */
        if (cs_rem == 0 && running_idx == -1 && ready_len > 0) {
            int32_t pos = pick_from_ready(algo, procs, ready_q, ready_len);
            int32_t chosen_idx = ready_q[pos];
            remove_ready_at(ready_q, &ready_len, pos);

            bool is_switch = (last_cpu_pid != -1 && last_cpu_pid != procs[chosen_idx].pid);
            if (is_switch) {
                context_switches++;
            }
            if (is_switch && cs_cost > 0) {
                pending_idx = chosen_idx;
                cs_rem = cs_cost;
            } else {
                running_idx = chosen_idx;
                procs[running_idx].state = PROC_RUNNING;
                quantum_rem = quantum;
            }
        }

        /* 6. Record tick trace and advance CPU / CS / Idle */
        if (traces && trace_count < MAX_SIM_TICKS) {
            TraceRec *tr = &traces[trace_count++];
            tr->tick = tick;
            tr->r_len = ready_len;
            for (int32_t i = 0; i < ready_len; i++) tr->ready[i] = ready_q[i];
            tr->b_len = blocked_len;
            for (int32_t i = 0; i < blocked_len; i++) tr->blocked[i] = blocked_list[i];

            if (cs_rem > 0) {
                tr->kind = 2;
                tr->pid = (pending_idx >= 0) ? procs[pending_idx].pid : -1;
            } else if (running_idx >= 0) {
                tr->kind = 1;
                tr->pid = procs[running_idx].pid;
            } else {
                tr->kind = 0;
                tr->pid = -1;
            }
        }

        if (cs_rem > 0) {
            cs_ticks++;
            cs_rem--;
            if (cs_rem == 0 && pending_idx >= 0) {
                running_idx = pending_idx;
                procs[running_idx].state = PROC_RUNNING;
                quantum_rem = quantum;
                pending_idx = -1;
            }
        } else if (running_idx >= 0) {
            SimBurstProcess *cur = &procs[running_idx];
            if (cur->first_run == -1) {
                cur->first_run = tick;
            }
            last_cpu_pid = cur->pid;
            cur->rem_in_burst--;
            quantum_rem--;
            busy_ticks++;

            if (cur->rem_in_burst == 0) {
                cur->burst_idx++;
                while (cur->burst_idx < cur->n_bursts &&
                       cur->bursts[cur->burst_idx] == 0) {
                    cur->burst_idx++;
                }
                if (cur->burst_idx >= cur->n_bursts) {
                    cur->state = PROC_DONE;
                    cur->completion = tick + 1;
                    done_count++;
                    running_idx = -1;
                } else if (cur->burst_idx % 2 == 1) {
                    cur->state = PROC_BLOCKED;
                    cur->rem_in_burst = cur->bursts[cur->burst_idx];
                    running_idx = -1;
                } else {
                    cur->rem_in_burst = cur->bursts[cur->burst_idx];
                    if (algo == ALGO_ROUND_ROBIN && quantum_rem == 0) {
                        rr_preempt_idx = running_idx;
                        running_idx = -1;
                    }
                }
            } else if (algo == ALGO_ROUND_ROBIN && quantum_rem == 0) {
                rr_preempt_idx = running_idx;
                running_idx = -1;
            }
        } else {
            idle_ticks++;
        }

        /* 7. Advance I/O for processes that were already BLOCKED at start of tick */
        for (int32_t i = 0; i < n_proc; i++) {
            if (!was_blocked[i]) continue;
            procs[i].rem_in_burst--;
            if (procs[i].rem_in_burst == 0) {
                procs[i].burst_idx++;
                while (procs[i].burst_idx < procs[i].n_bursts &&
                       procs[i].bursts[procs[i].burst_idx] == 0) {
                    procs[i].burst_idx++;
                }
                if (procs[i].burst_idx >= procs[i].n_bursts) {
                    procs[i].state = PROC_DONE;
                    procs[i].completion = tick + 1;
                    done_count++;
                } else if (procs[i].burst_idx % 2 == 1) {
                    procs[i].state = PROC_BLOCKED;
                    procs[i].rem_in_burst = procs[i].bursts[procs[i].burst_idx];
                } else {
                    procs[i].rem_in_burst = procs[i].bursts[procs[i].burst_idx];
                    unblocked_flag[i] = 1;
                }
            }
        }

        tick++;
    }

    int32_t makespan = tick;
    for (int32_t i = 0; i < n_proc; i++) {
        if (procs[i].state != PROC_DONE) {
            procs[i].completion = makespan;
        }
        if (procs[i].first_run == -1) {
            procs[i].first_run = procs[i].arrival;
        }
        procs[i].turnaround = procs[i].completion - procs[i].arrival;
        procs[i].waiting = procs[i].turnaround - procs[i].total_cpu - procs[i].total_io;
        if (procs[i].waiting < 0) procs[i].waiting = 0;
        procs[i].response = procs[i].first_run - procs[i].arrival;
        if (procs[i].response < 0) procs[i].response = 0;

        printf("PROC %d %d %d %d %d %d %d\n",
               procs[i].pid,
               procs[i].completion,
               procs[i].turnaround,
               procs[i].waiting,
               procs[i].response,
               procs[i].total_cpu,
               procs[i].total_io);
    }

    int32_t util_x100 = (makespan > 0) ? (int32_t)((busy_ticks * 10000LL) / makespan) : 0;
    printf("SUMMARY %d %d %d %d %d %d\n",
           makespan, busy_ticks, idle_ticks, cs_ticks, context_switches, util_x100);

    if (traces) {
        for (int32_t i = 0; i < trace_count; i++) {
            const char *kind_str = (traces[i].kind == 1) ? "RUN" :
                                   (traces[i].kind == 2) ? "CS" : "IDLE";
            printf("TRACE %d %s %d ", traces[i].tick, kind_str, traces[i].pid);
            print_pid_csv(procs, traces[i].ready, traces[i].r_len);
            printf(" ");
            print_pid_csv(procs, traces[i].blocked, traces[i].b_len);
            printf("\n");
        }
        free(traces);
    }

    printf("DONE\n");
    fflush(stdout);
    return EXIT_SUCCESS;
}

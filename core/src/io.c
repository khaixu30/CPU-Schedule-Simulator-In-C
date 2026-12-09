#include "io.h"

#include <stdio.h>

#define LINE_BUF_SIZE 32

int32_t io_read_int_line(void) {
    char buf[LINE_BUF_SIZE];
    int idx = 0;
    int ch;

    while ((ch = fgetc(stdin)) != EOF) {
        if (ch == '\n') {
            break;
        }
        if (ch == '\r') {
            continue;
        }
        if (idx < LINE_BUF_SIZE - 2) {
            buf[idx++] = (char)ch;
        }
    }
    buf[idx] = '\0';

    int32_t value = 0;
    for (int i = 0; buf[i] != '\0'; i++) {
        if (buf[i] >= '0' && buf[i] <= '9') {
            value = value * 10 + (buf[i] - '0');
        }
    }

    return value;
}

void io_print_results(const Process procs[], int32_t n_proc) {
    for (int32_t i = 0; i < n_proc; i++) {
        printf("%d %d %d %d\n",
               procs[i].pid,
               procs[i].completion,
               procs[i].turnaround,
               procs[i].waiting);
    }
    printf("DONE\n");
    fflush(stdout);
}

#ifndef IO_H
#define IO_H

#include "scheduler.h"

/**
 * Reads one line from stdin and parses a non-negative decimal integer.
 * Handles both LF and CRLF line endings.
 */
int32_t io_read_int_line(void);

/**
 * Prints scheduling results for each process followed by "DONE\n".
 */
void io_print_results(const Process procs[], int32_t n_proc);

#endif /* IO_H */

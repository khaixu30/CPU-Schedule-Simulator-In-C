CC      := gcc
CFLAGS  := -Wall -Wextra -std=c11 -O2 -Iinclude
TARGET  := build/scheduler

SRCS    := src/main.c src/io.c src/scheduler.c src/fcfs.c src/sjf.c src/priority.c src/srtf.c src/round_robin.c src/cpu_sim.c
OBJS    := $(patsubst src/%.c,build/obj/%.o,$(SRCS))
HDRS    := include/scheduler.h include/algorithms.h include/io.h include/cpu_sim.h

.PHONY: all clean

all: $(TARGET)

$(TARGET): $(OBJS) | build
	$(CC) $(CFLAGS) -o $@ $^

build/obj/%.o: src/%.c $(HDRS) | build/obj
	$(CC) $(CFLAGS) -c -o $@ $<

build:
	mkdir -p build

build/obj:
	mkdir -p build/obj

clean:
	rm -rf build

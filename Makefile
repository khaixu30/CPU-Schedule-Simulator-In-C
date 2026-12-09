.PHONY: all build run clean

all: build

build:
	$(MAKE) -C core

run: build
	python3 gui/main.py

clean:
	$(MAKE) -C core clean
	rm -rf gui/__pycache__ gui/simulator/__pycache__ logs

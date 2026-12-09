#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Building C scheduling engine..."
make -C "$ROOT_DIR/core"

echo "Launching CPU Scheduling Simulator GUI..."
exec python3 "$ROOT_DIR/gui/main.py" "$@"

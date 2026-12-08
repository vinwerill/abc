#!/usr/bin/env bash
set -euo pipefail
# Set TILE_WORDS/BUFFER_RECYCLING; each invocation gets a unique batch directory.
bash "$(dirname "$0")/mpi_multi_node.sh" memory

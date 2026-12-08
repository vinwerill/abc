#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash scripts/build_mpi.sh
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
python3 benchmarks/test_mpi.py --out "results/mpi/correctness/$stamp"
python3 benchmarks/run_mpi_benchmark.py --run-id "$stamp" "$@"
python3 benchmarks/collect_mpi_results.py --run-id "$stamp"
python3 benchmarks/plot_mpi_results.py --run-id "$stamp"

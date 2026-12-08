#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for path in scripts/*mpi*.sh scripts/mpi_scalability.sbatch; do bash -n "$path"; done
python3 -m py_compile benchmarks/check_mpi_environment.py benchmarks/test_mpi.py benchmarks/run_mpi_benchmark.py benchmarks/collect_mpi_results.py benchmarks/plot_mpi_results.py
g++ -std=c++17 -O2 -pthread -Wno-unused-result -Iinclude -Isrc benchmarks/test_mpi_partition.cpp -o build/mpi/test_partition
./build/mpi/test_partition
# A SLURM script must reject execution without an allocation, before srun.
if env -u SLURM_JOB_ID bash scripts/mpi_multi_node.sh strong > build/mpi/slurm-no-allocation.log 2>&1; then
  echo 'SLURM allocation guard failed' >&2; exit 1
fi
grep -q 'Requires a real SLURM allocation' build/mpi/slurm-no-allocation.log
echo 'Shell/Python syntax, partition tests and SLURM allocation guard: PASS'

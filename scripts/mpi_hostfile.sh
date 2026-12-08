#!/usr/bin/env bash
# Alternative for clusters without SLURM; SSH and a shared checkout are required.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${HOSTFILE:?Set HOSTFILE to an actual Open MPI hostfile with available slots}"
: "${RANKS:?Set total MPI ranks within the granted resources}"
: "${THREADS_PER_RANK:?Set threads within each rank allocation}"
[[ -z "${SLURM_JOB_ID:-}" ]] || { echo 'Use the srun script within SLURM allocations.' >&2; exit 1; }
stamp="$(date -u +%Y%m%dT%H%M%SZ)-hostfile"
raw="results/mpi/raw/$stamp"; logs="results/mpi/logs/$stamp"
mkdir -p "$raw" "$logs"
export AIG_RUN_ID="$stamp" AIG_GIT_COMMIT="$(git rev-parse HEAD)"
cp "$HOSTFILE" "$logs/hostfile.txt"
mpirun --hostfile "$HOSTFILE" --nooversubscribe --bind-to none --map-by slot \
  --wdir "$PWD" -np "$RANKS" ./build/mpi/benchmark_mpi \
  --circuit "${CIRCUIT:-benchmarks/epfl/arithmetic/multiplier.aig}" \
  --patterns "${PATTERNS:-65536}" --threads "$THREADS_PER_RANK" \
  --simd "${SIMD:-packed}" --groups "${GROUPS_COUNT:-4}" \
  --tile-words "${TILE_WORDS:-64}" --mpi-schedule "${MPI_SCHEDULE:-static}" \
  --mpi-chunk "${MPI_CHUNK_SIZE:-4}" --thread-schedule dynamic \
  --warmup "${WARMUP:-3}" --repeat "${REPEAT:-10}" --seed 42 --verify \
  --csv "$raw/timing-direct.csv" --json "$logs/$stamp.jsonl" "$@"
python3 benchmarks/collect_mpi_results.py --run-id "$stamp" --import-logs
python3 benchmarks/plot_mpi_results.py --run-id "$stamp"

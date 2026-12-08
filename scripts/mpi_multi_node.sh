#!/usr/bin/env bash
# Run inside an allocation. Builds must be completed on the cluster beforehand.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${SLURM_JOB_ID:?Requires a real SLURM allocation; do not run on login nodes}"
: "${SLURM_JOB_NUM_NODES:?Missing allocation size}"
command -v srun >/dev/null
test -x build/mpi/benchmark_mpi || { echo 'Run bash scripts/build_mpi.sh on the cluster first.' >&2; exit 1; }
suite="${1:-strong}"
case "$suite" in strong|weak|static|hybrid|dynamic|weighted|memory|all) ;; *) echo 'Unknown suite' >&2; exit 1;; esac
plugin="${MPI_PLUGIN:-pmix}"
plugin_list="$(srun --mpi=list 2>&1)"
printf '%s\n' "$plugin_list"
grep -Fq "$plugin" <<< "$plugin_list" || { echo 'Requested MPI plugin unavailable; set MPI_PLUGIN for this cluster.' >&2; exit 1; }
threads="${THREADS_PER_RANK:-${SLURM_CPUS_PER_TASK:-1}}"
rpn="${RANKS_PER_NODE:-1}"
allocated_tasks="${SLURM_NTASKS:?SLURM_NTASKS is required}"
if (( threads > ${SLURM_CPUS_PER_TASK:-1} || threads < 1 || rpn < 1 )); then echo 'Invalid threads/ranks for allocation' >&2; exit 1; fi
simd="${SIMD:-packed}" # Safe common ISA by default; set avx2 only after checking all nodes.
circuit="${CIRCUIT:-benchmarks/epfl/arithmetic/multiplier.aig}"
test -f "$circuit" || { echo "Missing circuit: $circuit" >&2; exit 1; }
stamp="${AIG_BATCH_ID:-$(date -u +%Y%m%dT%H%M%SZ)-job${SLURM_JOB_ID}}"
raw="results/mpi/raw/$stamp"; logs="results/mpi/logs/$stamp"
mkdir -p "$raw" "$logs"
export AIG_GIT_COMMIT="$(git rev-parse HEAD)"
{
  date -u; printf 'job=%s nodes=%s nodelist=%s plugin=%s\n' "$SLURM_JOB_ID" "$SLURM_JOB_NUM_NODES" "$SLURM_NODELIST" "$plugin"
  printf 'ranks_per_node=%s threads_per_rank=%s simd=%s\n' "$rpn" "$threads" "$simd"
  scontrol show job "$SLURM_JOB_ID"
  ompi_info --version
  printf '%s\n' "$plugin_list"
} > "$logs/allocation.log" 2>&1
# Probe actual model/ISA/memory on each allocated node, not partition names.
srun --mpi="$plugin" --nodes="$SLURM_JOB_NUM_NODES" --ntasks="$SLURM_JOB_NUM_NODES" --ntasks-per-node=1 --cpus-per-task=1 \
  bash -c 'hostname; lscpu; free -h; grep Cpus_allowed_list /proc/self/status' > "$logs/nodes.log" 2>&1
if [[ "$simd" == avx2 ]]; then
  srun --mpi="$plugin" --nodes="$SLURM_JOB_NUM_NODES" --ntasks="$SLURM_JOB_NUM_NODES" --ntasks-per-node=1 --cpus-per-task=1 \
    bash -c 'grep -qm1 -w avx2 /proc/cpuinfo' || { echo 'AVX2 not supported on all nodes' >&2; exit 1; }
fi
run_case() {
  local nodes="$1" schedule="$2" patterns="$3" label="$4"
  local ranks=$((nodes*rpn))
  if (( nodes > SLURM_JOB_NUM_NODES || ranks > allocated_tasks )); then echo "Configuration exceeds allocation: $nodes nodes/$ranks ranks" >&2; exit 1; fi
  if [[ "$schedule" == dynamic || "$schedule" == guided ]] && (( ranks < 2 )); then echo "Skipping dedicated-master $ranks-rank configuration"; return; fi
  export AIG_RUN_ID="${stamp}-${label}-N${nodes}-R${ranks}-T${threads}"
  local extra=()
  if [[ "$schedule" == hardware ]]; then
    : "${HARDWARE_WEIGHTS:?Set one explicit positive weight per rank; record its hardware source}"
    extra+=(--weights "$HARDWARE_WEIGHTS")
  fi
  srun --mpi="$plugin" --nodes="$nodes" --ntasks="$ranks" --ntasks-per-node="$rpn" \
    --cpus-per-task="$threads" --cpu-bind=cores --distribution=block:block --kill-on-bad-exit=1 \
    ./build/mpi/benchmark_mpi --circuit "$circuit" --patterns "$patterns" \
    --threads "$threads" --simd "$simd" --groups "${GROUPS_COUNT:-4}" \
    --tile-words "${TILE_WORDS:-64}" --mpi-schedule "$schedule" \
    --mpi-chunk "${MPI_CHUNK_SIZE:-4}" --thread-schedule "${THREAD_SCHEDULE:-dynamic}" \
    --thread-chunk "${THREAD_CHUNK_SIZE:-1}" --input-distribution "${INPUT_DISTRIBUTION:-centralized}" \
    --layout "${COMMUNICATION_LAYOUT:-rank-major}" --communication "${COMMUNICATION_METHOD:-blocking}" \
    --buffer-recycling "${BUFFER_RECYCLING:-1}" --metadata-reuse "${METADATA_REUSE:-1}" \
    --warmup "${WARMUP:-3}" --repeat "${REPEAT:-10}" --seed 42 --verify \
    --csv "$raw/timing-direct.csv" --json "$logs/${AIG_RUN_ID}.jsonl" "${extra[@]}"
}
if [[ "$suite" == strong || "$suite" == weak || "$suite" == all ]]; then
  for ((nodes=1; nodes<=SLURM_JOB_NUM_NODES; nodes*=2)); do
    [[ "$suite" == weak ]] || run_case "$nodes" static "${PATTERNS:-65536}" strong
    [[ "$suite" == strong ]] || run_case "$nodes" static "$(( ${PATTERNS_PER_RANK:-16384} * nodes * rpn ))" weak
  done
fi
if [[ "$suite" != strong && "$suite" != weak ]]; then
  schedules="static"
  case "$suite" in dynamic) schedules='dynamic guided';; weighted) schedules='static weighted';; all) schedules='static weighted dynamic guided';; esac
  for schedule in $schedules; do run_case "$SLURM_JOB_NUM_NODES" "$schedule" "${PATTERNS:-65536}" "$suite-$schedule"; done
fi
python3 benchmarks/collect_mpi_results.py --run-id "$stamp" --import-logs
python3 benchmarks/plot_mpi_results.py --run-id "$stamp"
if command -v sacct >/dev/null; then
  sacct -j "$SLURM_JOB_ID" --format=JobID,NodeList,AllocCPUS,Elapsed,MaxRSS,MaxVMSize,State > "$logs/slurm-accounting.log"
fi
echo "Results: $raw (job still running: final SLURM accounting may need a later query)"

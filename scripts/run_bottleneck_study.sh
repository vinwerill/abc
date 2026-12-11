#!/usr/bin/env bash
# Run sequentially: concurrent benchmark processes would contaminate timings.
set -euo pipefail
cd "$(dirname "$0")/.."
prefix="${1:-bottleneck-$(date -u +%Y%m%dT%H%M%SZ)}"
phase="${2:-all}"
screen_run="${3:-results/compare/${prefix}-screen}"
if [[ "$phase" != all && "$phase" != focus ]]; then
  echo 'Usage: bash scripts/run_bottleneck_study.sh [new-prefix] [all|focus] [existing-screen-directory]' >&2
  exit 2
fi
if [[ "$phase" == all ]]; then
  bash scripts/build_compare.sh --with-mpi
  python3 benchmarks/compare_with_abc.py --no-build --no-plots \
    --circuit epfl:adder epfl:div epfl:log2 epfl:sqrt epfl:mem_ctrl \
      epfl:router epfl:arbiter openabc:c6288 openabc:sha256 openabc:aes \
    --patterns 4096 65536 --threads 8 --tile-words 8 64 --groups 4 \
    --mpi-config 2x4 8x1 --warmup 3 --repeat 10 --run-id "${prefix}-screen"
fi
python3 benchmarks/compare_with_abc.py --no-build --no-plots \
  --circuit epfl:log2 --patterns 65536 --seeds 42 43 44 \
  --backends current-pthread --threads 1 2 4 8 \
  --tile-words 4 8 16 32 64 128 --groups 1 \
  --warmup 5 --repeat 15 --run-id "${prefix}-focus-log2"
python3 benchmarks/compare_with_abc.py --no-build --no-plots \
  --circuit epfl:router --patterns 4096 65536 1048576 --seeds 42 43 44 \
  --backends current-pthread --threads 1 2 4 8 --tile-words 8 64 --groups 1 \
  --mpi-config 1x1 2x1 4x1 8x1 --warmup 5 --repeat 15 \
  --run-id "${prefix}-focus-router"
python3 benchmarks/analyze_bottlenecks.py --runs \
  "$screen_run" \
  "results/compare/${prefix}-focus-log2" \
  "results/compare/${prefix}-focus-router" \
  --out "results/compare/${prefix}-analysis"

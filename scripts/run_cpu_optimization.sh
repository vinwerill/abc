#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
prefix="${1:-cpu-opt-$(date -u +%Y%m%dT%H%M%SZ)}"
before="${2:-build/optimization/before/compare_worker}"
[[ -f "$before" ]] || { echo "Missing frozen pre-change worker: $before" >&2; exit 2; }
python3 benchmarks/compare_cpu_optimization.py --before "$before" \
  --source-runs results/compare/bottleneck-screen-20261211 results/compare/abc-vs-current-20261211 \
  --circuit epfl:adder epfl:div epfl:log2 epfl:sqrt epfl:mem_ctrl epfl:router \
    epfl:arbiter openabc:c6288 openabc:sha256 openabc:aes openabc:i10 openabc:i2c epfl:multiplier \
  --patterns 4096 65536 --threads 8 --tile-words 8 64 --groups 4 --seeds 42 \
  --warmup 5 --repeat 15 --run-id "${prefix}-broad"
python3 benchmarks/compare_cpu_optimization.py --before "$before" \
  --source-runs results/compare/bottleneck-screen-20261211 results/compare/abc-vs-current-20261211 \
  --circuit epfl:router epfl:log2 epfl:multiplier \
  --patterns 4096 65536 --threads 1 4 8 --tile-words 8 64 --groups 1 --seeds 42 43 44 \
  --warmup 5 --repeat 15 --run-id "${prefix}-focus"
python3 benchmarks/analyze_cpu_optimization.py --runs \
  "results/optimization/${prefix}-broad" "results/optimization/${prefix}-focus" \
  --out "results/optimization/${prefix}-analysis"

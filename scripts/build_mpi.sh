#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/mpi
compiler="${CXX:-g++}"
mpi_compiler="${MPICXX:-mpicxx}"
command -v "$mpi_compiler" >/dev/null || { echo 'Load/install MPI compiler/runtime first.' >&2; exit 1; }
json_flags=()
if [[ -n "${JSON_INCLUDE:-}" ]]; then json_flags+=(-I "$JSON_INCLUDE"); fi
if ! printf '#include <nlohmann/json.hpp>\n' | "$compiler" "${json_flags[@]}" -x c++ -fsyntax-only -; then
  echo 'Install nlohmann-json3-dev or set JSON_INCLUDE to the directory containing nlohmann/.' >&2; exit 1
fi
# No -march=native: AVX2 functions use runtime-checked per-function targets.
flags=(-std=c++17 -O3 -g0 -pthread -Wall -Wextra -Wno-unused-function -Wno-unused-but-set-variable -Wno-unused-result -Iinclude -Isrc)
"$compiler" "${flags[@]}" "${json_flags[@]}" -DCPU_ONLY src/mpi/mpi_main.cpp -o build/mpi/benchmark_cpu
"$mpi_compiler" "${flags[@]}" "${json_flags[@]}" src/mpi/mpi_main.cpp -o build/mpi/benchmark_mpi

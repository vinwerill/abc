#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/compare
cc="${CC:-gcc}"; cxx="${CXX:-g++}"
json_flags=(); if [[ -n "${JSON_INCLUDE:-}" ]]; then json_flags+=(-I "$JSON_INCLUDE"); fi
if [[ ! -f libabc.a ]]; then
  make -j"${BUILD_JOBS:-4}" ABC_USE_NO_READLINE=1 libabc.a
fi
# Compile the unchanged original hot simulator sources with the same -O3
# optimization level as the current backend. All other ABC support is linked
# from libabc.a. Separate objects prevent comparing -O ABC kernels against -O3.
cflags=(-O3 -g0 -ffunction-sections -fdata-sections -DABC_USE_STDINT_H=1 -Isrc)
"$cc" -std=gnu11 "${cflags[@]}" -c src/aig/gia/giaSimBase.c -o build/compare/abc_giaSimBase.o
"$cc" -std=gnu11 "${cflags[@]}" -c src/aig/gia/giaSim.c -o build/compare/abc_giaSim.o
"$cxx" -std=c++17 -O3 -g0 -pthread -DABC_USE_STDINT_H=1 -Iinclude -Isrc "${json_flags[@]}" \
  -Wno-unused-function -Wno-unused-but-set-variable -Wno-unused-result \
  benchmarks/compare_worker.cpp build/compare/abc_giaSimBase.o build/compare/abc_giaSim.o \
  libabc.a -Wl,--gc-sections -Wl,--strip-all -lm -ldl -lpthread \
  ${ABC_EXTRA_LIBS:-} -o build/compare/compare_worker
{
  "$cc" --version | head -1
  "$cxx" --version | head -1
  printf 'Unmodified giaSimBase.c and giaSim.c compiled at -O3; support from libabc.a\n'
  sha256sum benchmarks/compare_worker.cpp include/mpi/cpu_backend.hpp include/mpi/benchmark_io.hpp \
    src/mpi/mpi_main.cpp src/aig/gia/giaSimBase.c src/aig/gia/giaSim.c libabc.a build/compare/compare_worker
} > build/compare/build-provenance.txt
if [[ "${1:-}" == --with-mpi ]]; then
  bash scripts/build_mpi.sh
  sha256sum build/mpi/benchmark_mpi >> build/compare/build-provenance.txt
fi

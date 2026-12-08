# CPU Optimization

本次建立的 benchmark CPU backend 位於 [cpu_backend.hpp](../include/mpi/cpu_backend.hpp)。ABC 原本的 `giaSimBase.c`／`giaSim.c` 未修改。

實作順序為 scalar oracle → uint64_t bit packing → AVX2 → GROUPS specialization → pattern tiling → persistent pthread pool → static／dynamic thread queue → buffer recycling。資料與 gate 語意沿用 ABC MiniAIG parser 與 AND／complemented-edge 定義。

單機 CPU-only binary 使用同一 local kernel，沒有連結 MPI；因此可公平比較 MPI wrapper 與 runtime 的額外成本。`runabc -t` 的 synthesis-session 測試不是本次 pattern-level pthread backend。

實際 scalar／packed／SIMD baseline、GROUPS 與 tile-size 敏感度保存在 results/mpi 的獨立批次，詳細比較見 [MPI_BENCHMARK_REPORT.md](MPI_BENCHMARK_REPORT.md)。效能結論限於實測 circuits／patterns／WSL 環境。

已發現 multiplier 的 tile=8 在第一批受控 tiling 測試中顯著優於 tile=64，並另開新批固定資源比較，未覆蓋舊資料。可能原因是 intermediate working set／cache locality；目前沒有硬體 cache counters 證據，不能斷言已量測到 cache-miss reduction。

MPI-only／Hybrid 整合方式與支援範圍見 [MPI_OPTIMIZATION.md](MPI_OPTIMIZATION.md)；重現步驟見 [MPI_REPRODUCIBILITY.md](MPI_REPRODUCIBILITY.md)。

# MPI Experiment Log

本紀錄區分「新增實作」、「既有實作的參數調整」與「量測後修正」。完整檔案／函式／程式碼紀錄見 [MPI_IMPLEMENTATION_CHANGES.md](MPI_IMPLEMENTATION_CHANGES.md)；實際 unified diffs 與檔案清單見 [changes](../results/mpi/changes/file_inventory.csv)。原始 CSV／JSONL 與量測時的 snapshots 保留不變。

## MPI-LOCAL-01 初始受控 sweep

### Objective

比較相同 logical CPU 資源下 single-thread／pthread／MPI／Hybrid 的 request latency 與記憶體。

### Hypothesis

MPI 分配可能提升 throughput；較多 ranks 可能增加 runtime／memory 成本。

### Implementation Changes

這批之前新增獨立 benchmark backend；不是修改 ABC 原有 `giaSimBase.c`。

| 新增檔案 | 實際函式／修改 | 對照 CLI／量測 |
|---|---|---|
| `include/mpi/cpu_backend.hpp` | `read_circuit()` 重用 MiniAIG parser；新增 POD circuit、depth／width；`scalar()` 完整 oracle；`input_word()`／`generate()` 固定 global input identity；`mask_tail()` 清除無效 bits | 全部設定的 correctness 與 circuit statistics |
| 同上 | `packed()` 64-bit bit packing；`avx<G>()` AVX2 + GROUPS=1/2/4/8；`select_kernel()` runtime ISA 檢查 | `--simd`、`--groups`；cpu_baselines／groups |
| 同上 | `Pool::tile()` 每 worker 只配置當前 tile；`Pool::execute()` static 或 atomic queue；constructor／`entry()` 建立 persistent pthreads；recycling 分支重用 buffer | `--tile-words`、`--threads`、`--thread-schedule`、`--thread-chunk`、`--buffer-recycling` |
| 同上 | `equal_partition()` 避免乘法 overflow；`weighted_partition()` 以完整 tiles 做 largest remainder | static／weighted／hardware 分配 |
| `src/mpi/mpi_main.cpp` | `broadcast_circuit()` 傳 POD arrays；`static_round()` 分配 local words、重用 CPU pool、收集輸出；`rank_cpus()` 分配不重疊 CPUs | MPI-only／Hybrid、fixed_resources／scaling |
| 同上 | `static_round()` rank-major pack/reorder；`per_pi_transfer()` 逐 PI／PO transfer，INT_MAX window fallback；distributed input generation；metadata／buffer reuse | `--layout`、`--input-distribution`、`--communication`、`--metadata-reuse` |
| 同上 | `dynamic_round()` dedicated master、REQUEST/ASSIGN/RESULT/TERMINATE、ANY_SOURCE、inflight／seen tiles 驗證；guided chunk 縮小尾端工作 | `--mpi-schedule dynamic/guided`、`--mpi-chunk` |
| 同上 | `main()` 獨立 calibration + Allgather 權重；完整 scalar verification；max-rank elapsed、RSS／PSS 與 rank 0 統一寫檔 | weighted／timing／memory／rank stats |
| `scripts/build_mpi.sh` | CPU_ONLY 分支不連結 MPI；另一個 binary 用 mpicxx；兩者共用同一 local kernel | CPU baseline 與 MPI wrapper 可比較 |
| `benchmarks/run_mpi_benchmark.py` | `cases()` 定義受控設定；`available_cpus()` 固定 cpuset；`main()` 隨機化順序、記錄 command/hash；`ingest()` 即時追加 CSV／Markdown | 123 組、每組 3 warmups + 10 repeats |

實際 source 內容：[第一批新增 patch](../results/mpi/changes/initial_cpu_mpi.patch)；逐項函式與程式碼：[階段 A](MPI_IMPLEMENTATION_CHANGES.md#階段-a第一批實驗前新增的核心)。上述功能在同一 backend 內以選項切換，沒有假稱每項都各存一份獨立歷史 source。

### Hardware Configuration

WSL、i5-13500H、同一組 8 logical CPUs；非多節點。

### Controlled Variables

同 circuit、seed=42、AVX2 kernel、固定 cpuset；每項 experiment 的 defaults／overrides 見 manifest；3 warmups／10 repeats。

### Manipulated Variables

分組改 ranks／threads、pattern count、scheduling、chunks、GROUPS、tile、layout、input generation 或 recycling；不將跨資源 ablation 當單因子效果。

### Correctness Results

全部 measured repeats 與完整 scalar output 一致。

### Execution Time

| Version | Compute max (ms) | Scatter max (ms) | Gather max (ms) | Total (ms) |
|---|---|---|---|---|
| mpi 1×1 | 14.8387 | 0.0799 | 0.1454 | 15.4444 |
| hybrid 2×4 | 20.2870 | 0.3812 | 0.7136 | 20.9401 |
| pthread 1×8 | 21.5363 | 0.0000 | 0.0000 | 21.9833 |
| hybrid 4×2 | 21.6650 | 0.6658 | 3.0035 | 22.6952 |
| mpi 8×1 | 21.3619 | 1.0080 | 6.2663 | 22.7732 |
| hybrid 1×8 | 22.1574 | 0.1019 | 0.1812 | 22.9565 |
| cpu-single 1×1 | 17.4245 | 0.0000 | 0.0000 | 17.9035 |

### Memory Usage

| Version | Rank peak (MiB) | Sum rank peaks (MiB) |
|---|---|---|
| mpi 1×1 | 41.4297 | 41.4297 |
| hybrid 2×4 | 80.0625 | 154.5156 |
| pthread 1×8 | 116.1602 | 116.1602 |
| hybrid 4×2 | 52.8281 | 196.1602 |
| mpi 8×1 | 40.2969 | 280.8086 |
| hybrid 1×8 | 134.2852 | 134.2852 |
| cpu-single 1×1 | 24.0586 | 24.0586 |

### Workload Distribution

每 rank 的 host、words、tiles、compute／wait，以及每 thread 的 CPU 與 tiles 已保存在 rank_stats.csv／thread_stats.csv；不是從平均 throughput 推算。

### Analysis

初始 tile=64 的大 working set 限制 throughput；memory_tiling 的 tile=8 提供較低時間與 RSS，需追查。

### Decision

Conditional：保留實作與慢結果；tile sweep 發現 working-set 問題，另做 follow-up。

### Next Experiment

以新批次做 tile=8 fixed-resource follow-up。

逐設定即時紀錄：[EXPERIMENT_LOG.md](../results/mpi/logs/single-node-20261208-v1/EXPERIMENT_LOG.md)。

## MPI-LOCAL-02 tile=8 follow-up

### Objective

比較相同 logical CPU 資源下 single-thread／pthread／MPI／Hybrid 的 request latency 與記憶體。

### Hypothesis

縮小 intermediate working set 後，重新比較固定資源，避免用不合適 tile 判斷 MPI。

### Implementation Changes

這批沒有重寫 CPU／MPI kernel。經 snapshot SHA256 比對，兩批的 `include/mpi/cpu_backend.hpp` 與 `src/mpi/mpi_main.cpp` 完全相同；在三個有保存 snapshot 的 benchmark 核心檔案中，實際 source 修改只在 `benchmarks/run_mpi_benchmark.py::main()`：

1. 新增 `--tile-words` 選項（預設仍是 64），讓未明示 tile 的設定可使用該次指定值。
2. `--experiment` 從單一名稱篩選改為逗號分隔的多組篩選。
3. defaults 的 `tile_words` 從固定 64 改讀 `args.tile_words`。
4. manifest 新增 `default_tile_words`，保存實際使用值。

這批以 `--tile-words 8` 執行 82 組設定；不是永久將 Config／CLI 預設改成 8。`without_tiling` 等有明示 tile override 的設定仍採自己的值。

```bash
python3 benchmarks/run_mpi_benchmark.py \
  --run-id single-node-20261208-tile8 --tile-words 8 \
  --experiment fixed_resources,strong_scaling_single_node,pattern_crossover,hierarchical_scheduling,groups,ablation
```

真實變更：[tile8_followup.patch](../results/mpi/changes/tile8_followup.patch)；作用與限制：[階段 B](MPI_IMPLEMENTATION_CHANGES.md#階段-b第二批-tile8-真正改了什麼)。縮小 tile 使用的是第一批就已存在的 `Pool::tile()`，減少 intermediate working set；不是新 SIMD algorithm。

### Hardware Configuration

WSL、i5-13500H、同一組 8 logical CPUs；非多節點。

### Controlled Variables

同 circuit、seed=42、AVX2 kernel、固定 cpuset；每項 experiment 的 defaults／overrides 見 manifest；3 warmups／10 repeats。

### Manipulated Variables

分組改 ranks／threads、pattern count、scheduling、chunks、GROUPS、tile、layout、input generation 或 recycling；不將跨資源 ablation 當單因子效果。

### Correctness Results

全部 measured repeats 與完整 scalar output 一致。

### Execution Time

| Version | Compute max (ms) | Scatter max (ms) | Gather max (ms) | Total (ms) |
|---|---|---|---|---|
| pthread 1×8 | 3.0073 | 0.0000 | 0.0000 | 3.3356 |
| hybrid 2×4 | 3.1967 | 0.4239 | 0.2752 | 3.9718 |
| hybrid 4×2 | 3.5893 | 0.6041 | 0.9915 | 4.4919 |
| mpi 8×1 | 4.8053 | 0.9131 | 2.1578 | 6.0420 |
| mpi 1×1 | 9.9354 | 0.0753 | 0.0826 | 10.4470 |
| hybrid 1×8 | 3.0808 | 0.0830 | 0.1441 | 3.7624 |
| cpu-single 1×1 | 10.1750 | 0.0000 | 0.0000 | 10.5457 |

### Memory Usage

| Version | Rank peak (MiB) | Sum rank peaks (MiB) |
|---|---|---|
| pthread 1×8 | 23.0469 | 23.0469 |
| hybrid 2×4 | 33.5586 | 61.5586 |
| hybrid 4×2 | 29.6719 | 103.1406 |
| mpi 8×1 | 28.4883 | 186.8906 |
| mpi 1×1 | 29.6758 | 29.6758 |
| hybrid 1×8 | 41.0586 | 41.0586 |
| cpu-single 1×1 | 23.3789 | 23.3789 |

### Workload Distribution

每 rank 的 host、words、tiles、compute／wait，以及每 thread 的 CPU 與 tiles 已保存在 rank_stats.csv／thread_stats.csv；不是從平均 throughput 推算。

### Analysis

tile=8 改善 multiplier；固定 8 CPUs 時 pthread 仍勝過 MPI。Dynamic 改善 LBE 但 master 與 communication 成本使總時間增加。

### Decision

Keep：保留 tile=8 單機候選；單節點優先 pthread，MPI 保留為多節點可選 backend。

### Next Experiment

在實際叢集先做小型 MPI smoke，再以相同資源執行多節點 strong／weak scaling；異質 weighted 結論等待實測。

逐設定即時紀錄：[EXPERIMENT_LOG.md](../results/mpi/logs/single-node-20261208-tile8/EXPERIMENT_LOG.md)。

## MPI-POST-01 量測結束後的修正（不是新的效能實驗）

| 檔案／函式 | 實際修改前 → 修改後 | 驗證 |
|---|---|---|
| `cpu_backend.hpp::options()` | dynamic/guided 可能接受未實作的 communication/layout → 明確拒絕非 blocking rank-major 組合 | unsupported-combination regression |
| `mpi_main.cpp::check_node_memory()`、`main()` | 只有 per-rank cap → 增加 node aggregate estimate + 每 rank runtime 預留，限制為 MemAvailable 65% | schema2／oversized-memory checks |
| `mpi_main.cpp::main()` telemetry | active_compute_workers 記 configured slots → schema2 分列 configured slots、實際有 tiles 的 threads、active ranks | static／weighted／dynamic／guided regression |
| `collect_mpi_results.py::main()` | summary 沿用舊 raw 欄位 → 從 thread tiles 推導 actual_busy_threads_median；保留 configured 值 | 原始資料不改寫 |
| `scripts/build_mpi.sh` | 固定 compiler 與系統 JSON header path → CXX／MPICXX／JSON_INCLUDE 與 compiler header check | 重建與 syntax check |
| collector／plotter | 單機文案與 scaling 分組 → 增加 cluster 資料處理 | 本機資料處理；未在實際叢集執行 |

對照：[post_measurement_fixes.patch](../results/mpi/changes/post_measurement_fixes.patch)。其他 build／analysis／多節點腳本的逐檔用途見 [實際修改紀錄](MPI_IMPLEMENTATION_CHANGES.md#分析工具建置與多節點腳本)。

這些修正沒有被回填成兩批量測所用程式。量測結果對應 archived sources；修正後版本只做對應 regression checks，未宣稱重新量測 2,050 次。

## DOC-01 補齊實際修改紀錄

新增 MPI_IMPLEMENTATION_CHANGES.md、document_mpi_changes.py、實際 patch／inventory／hash manifest；更新本 log 的生成器，分列兩批實際修改並加入 `--log-only`。本次只補文件與差異產物，不改 CPU／MPI 演算法或原始 benchmark 數據，不重跑效能實驗。

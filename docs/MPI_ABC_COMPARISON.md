# ABC 原版與目前版本的可選電路 Benchmark

新增`--cpu-policy autotune`／PowerShell `-CpuPolicy autotune`、`--cpu-tune-repeats`／`-CpuTuneRepeats`及`--cpu-min-gate-words`／`-CpuMinGateWords`。校準與快取生命週期、128K／256K／512K門檻及實際回本量測，請看 [Router／log2實驗](MPI_CPU_AUTOTUNE.md)。預設fixed與adaptive的128K預設門檻維持不變。

後續CPU優化可選 `--cpu-policy adaptive`（PowerShell `-CpuPolicy adaptive`），預設fixed。Adaptive把threads／tile當上限，會依工作量與working-set目標選擇effective設定；詳細方法、實際diff與前後實驗見 [CPU優化紀錄](MPI_CPU_OPTIMIZATION.md)。不能只看requested參數推論實際平行度，請同時看effective與busy telemetry。

## 目的與比較基準

使用同一份 AIG、同一份實際 input matrix，比較 ABC 原版 simulator 與目前 CPU／MPI backend 的完整輸出、時間、記憶體及加速比。電路可以從本機 OpenABC／EPFL 目錄選擇，也可指定 `.bench`／binary `.aig` 檔案或 CSV manifest。

原版 packed 基準是直接呼叫未修改的 `Gia_ManSimPatSimOut()`，不是把新增的 `scalar()` 稱為原版。另可選原版 `Gia_ManSimSimulateOne()` 作 scalar 對照。

新增檔案：

| 檔案 | 功能 |
|---|---|
| `benchmarks/compare_worker.cpp` | 單一 engine 的獨立 process；呼叫 ABC 原版 API 或現有 `Pool::run()` |
| `benchmarks/compare_with_abc.py` | 電路選擇、轉換、共同輸入、reference、測量、CSV 與報告 |
| `benchmarks/plot_abc_comparison.py` | 各電路／patterns 的時間、speedup、throughput、memory PNG／SVG |
| `include/mpi/benchmark_io.hpp` | Versioned input/output matrix、graph metadata 與逐 word mismatch 定位 |
| `scripts/build_compare.sh` | 建置 original／current comparison worker；可一併重建 MPI |
| `scripts/compare_abc.ps1` | PowerShell 到 WSL 的便利入口 |
| `benchmarks/test_abc_comparison.py` | 原版差異測試、邊界、錯誤輸入與 MPI external reference regression |

原版 `giaSimBase.c`／`giaSim.c` 保持不變；build script 將這兩個原始 hot simulator sources 以 `-O3` 編譯，與目前 backend 使用相同 optimization level。其他 ABC support 從本機 `libabc.a` 連結。Build provenance 保存 compiler、原版 source／library／executable hashes；若來源與 binary 不一致，`--no-build` 會拒絕執行。

## 快速開始

以下 Bash 命令在 WSL／Linux 的 repository root 執行。依賴延續 [MPI_REPRODUCIBILITY.md](MPI_REPRODUCIBILITY.md)：GCC-compatible C++17、MPI、nlohmann JSON、NumPy、Matplotlib、numactl。需要本機 `abc` 執行檔作 `.bench` 轉換；若還沒有 `libabc.a`，build script 會依 README 建立。

```bash
bash scripts/build_compare.sh --with-mpi
python3 benchmarks/compare_with_abc.py --list-circuits --dataset openabc
```

OpenABC 預設路徑是 sibling directory `../OpenABC`；EPFL 是 `benchmarks/epfl`。可用 `--openabc-root`／`--epfl-root` 改路徑。

### 選擇一個電路

```bash
python3 benchmarks/compare_with_abc.py --no-build \
  --circuit openabc:i10 \
  --patterns 4096 65536 --threads 8 --tile-words 8 \
  --warmup 3 --repeat 10 --run-id compare-i10-001
```

預設測 ABC packed、目前 packed、目前 SIMD single-thread、目前 pthread。結果保存到 `results/compare/compare-i10-001/`。

### 選擇多個電路

```bash
python3 benchmarks/compare_with_abc.py --no-build \
  --circuit openabc:i10 openabc:i2c epfl:multiplier \
  --patterns 4096 65536 --threads 1 2 4 8 \
  --tile-words 8 64 --groups 1 4 \
  --run-id compare-selected-001
```

CLI 預設會比較多種目前 backend；`--threads` 作用於 current-pthread，single-thread variants 固定為 1。MPI 與 CPU 的不同資源使用量會記錄在結果中，speedup 基準仍為原版單執行緒，不能把多核心 speedup 全部歸因於 SIMD。

### 指定自訂檔案或 manifest

```bash
python3 benchmarks/compare_with_abc.py --no-build \
  --circuit /path/to/design.bench /path/to/variant.aig \
  --patterns 4096 --threads 4 --run-id compare-custom-001

python3 benchmarks/compare_with_abc.py --no-build \
  --manifest benchmarks/openabc_selection.example.csv \
  --patterns 4096 --threads 4 --run-id compare-manifest-001
```

Manifest 支援 `source_path` 或 `aig_path`。相對路徑以 manifest 所在目錄解析；其他欄位為 `dataset,design_id,variant_id,recipe_id,step`。這些欄位會寫入結果，用來比較同一 design 不同 synthesis recipes 的結構變體。此工具尚未自動生成 recipes；需先準備變體 `.aig`／`.bench`。

只在確定資源與執行時間可接受時才使用全選：

```bash
python3 benchmarks/compare_with_abc.py --no-build \
  --dataset openabc --all-circuits --patterns 4096 --threads 8 \
  --run-id compare-openabc-all-001
```

### 加入原版 scalar 或 MPI／Hybrid

```bash
python3 benchmarks/compare_with_abc.py --no-build \
  --circuit openabc:i10 --patterns 65 4096 --threads 4 \
  --include-original-scalar --mpi-config 2x2 4x1 \
  --run-id compare-original-and-hybrid-001
```

原版 scalar 預設只測 `patterns <= 4096`；較大設定寫入 skipped 記錄，不偷偷縮減測資。需刻意測大 scalar 時設定 `--scalar-max-patterns` 並預估其 pattern-major `Vec_Int` 記憶體。

MPI 支援 `--mpi-schedule static|weighted|dynamic|guided`、`--mpi-chunk`，各 rank 內使用 `--thread-schedule`／`--thread-chunk`。MPI configs 以 ranks×threads 表示；dynamic／guided 的 rank 0 是 dedicated master，配置資源與真正有工作的 threads 會分開記錄。此比較 CLI 透過本機 mpirun 啟動，是單節點比較入口；跨節點仍使用既有 SLURM／hostfile 流程及相同 external input/reference protocol。

### PowerShell 入口

在 `C:\Parallel Programming\abc`：

```powershell
.\scripts\compare_abc.ps1 -ListCircuits -Dataset openabc

.\scripts\compare_abc.ps1 `
  -Circuit openabc:i10,openabc:i2c `
  -Patterns 4096,65536 -Threads 8 -TileWords 8 `
  -MpiConfig 2x4,8x1 -RunId compare-ps-001
```

首次會建置；已建置且 source hashes 未變時可加 `-NoBuild`。若指定檔案／manifest，請使用 WSL 路徑（例如 `/mnt/c/...`）或 repository-relative path；catalog IDs 不受 Windows／Linux 路徑差異影響。

## 原版差異驗證流程

1. `.bench` 在每個新 run 的獨立 staging directory 透過 ABC `read_bench; strash; write_aiger` 轉換；所有 engines 都讀這一份 `.aig`。
2. 預設執行 `cec -n` 比較轉換前後電路，按 PI／PO 順序對齊。原始名稱在 AIGER 可能未保留；不能把名稱不符當成 simulator mismatch，也不能在未確認順序時隨意忽略 mapping。
3. 檢查 binary AIGER header、零 latches、PI／PO 數量；不會將 sequential 電路默默 cut 成 combinational。
4. Python 產生一份 versioned binary input matrix，保存 seed、內容 SHA256；所有 engines 實際讀相同 bytes，不只約定同一 seed。
5. 原版 `Gia_ManSimPatSimOut()` 先生成 reference output。此 reference generation invocation 不算入 measured baseline；之後 baseline 與其他 variants 隨機排序執行。
6. 原版 reference wrapper 使用獨立的 binary AIGER decoder 與 ABC 的 `Gia_ManAppendCi/And/Co` 建構函式，逐節點建立未化簡的原始圖；新 backend 使用 MiniAIG parser。兩邊輸出的完整 gate／PI／PO metadata files 逐 bytes 比較，避免 loader 隱性優化或 I/O 順序差異。沒有直接使用 `Gia_AigerRead(...,fGiaSimple=1,...)`，因為該路徑仍會對部分 constant／identical-input AND 做化簡；邊界測試已偵測這種結構差異。
7. 每個 measured repeat 全量逐 word 比對原版 reference；最後輸出檔再作完整 binary comparison。Hash 只作摘要，不是唯一的 correctness 證據。
8. 不一致會列出 PO index、global pattern index、expected／actual bit，並將失敗寫入 status.csv。失敗／跳過設定不產生假造的速度或 memory。

目前加入既有 MPI main 的選項是 `--input-file`、`--reference-file`、`--output-file`、`--metadata-file`。External input 要求 centralized distribution；未給新選項時，既有 generated-pattern 路徑維持原本行為。

## 測量範圍與公平性

| 指標 | 定義 |
|---|---|
| `request_ms` | Inputs 已載入記憶體後，到 simulator API、輸出 layout／tail mask 完成；不含 verification／disk I/O |
| `compute_ms` | 原版 public simulator API 或目前 Pool::run()；MPI 為最大 rank local computation time |
| `output_processing_ms` | Original scalar 的 packed output conversion 等後處理；原版 packed 主要是 tail mask |
| `parse_ms`／`input_load_ms` | 讀電路／載入共同輸入，單獨記錄 |
| `verification_ms` | 全輸出比較成本；CPU comparison worker 另記，未混入 request |
| `launcher_wall_s` | 整個 process／MPI invocation，含 setup、I/O、warmups、repeats、驗證，不可除以 repeats 當 request |
| `throughput`／`geps` | 有效 patterns／second 與 gate evaluations／second |
| Peak／current RSS、PSS | 各 process 或 MPI ranks 的量測，包含 profile process lifetime／採樣時點的不同語意 |
| Speedup／efficiency | 相同 circuit／patterns／seed 的 ABC packed baseline median ÷目前版本，再除以配置 workers 作 efficiency |
| CPU utilization | Comparison worker 的 getrusage CPU time ÷ request wall ÷ threads；短測試有誤差，MPI 目前留空 |

ABC packed 原版在 API 內配置 full node-major intermediate array；目前 backend 保留自己的 tiling、thread pool 與 buffer reuse。這是實際原版 API 與現有 backend 的比較，不是將兩者強行改成相同 memory policy 的 kernel-only microbenchmark。

Original API 以 `-O3`、generic architecture flags 編譯，可能有 compiler auto-vectorization；目前 AVX2 使用 runtime-checked per-function target。Packed baseline 的 current kernel 明確停用 auto-vectorization。因此某個 current-packed 比原版慢是合理結果，應保留，不以 scalar 的慢時間冒充原版基準。

原版 APIs 不使用目前版本的 tile／groups；raw CSV 保留呼叫配置以便追蹤，報告與圖表則以 full buffer／scalar 標示，不能把原版列中的配置值當成 tiling 生效。

Peak RSS 包含 parse、metadata export、input/reference、warmup 與驗證。Sum of rank lifetime peaks 不是同時 job peak，shared pages 可重複計算，mpirun launcher 未加入 rank memory sum。這些欄位不得稱為整個 MPI job 的精確 peak。

新工具以 `/proc/self/status` 的 VmHWM 作主要 peak，另外保留 `getrusage` 的 ru_maxrss；後者可能帶有 fork/exec 前 launcher 的較高 RSS floor。既有 MPI main 的新 telemetry schema=3 同步採用此定義，舊 raw measurements 未重寫；不同 schema 的 RSS 不可未核對定義就混用。

## 電路大小與記憶體限制

原版 full buffer 約為 `nodes × ceil(patterns/64) × 8` bytes，較大的 OpenABC 電路可能超出記憶體；runner 先估算並以 `--memory-budget-mib`（預設 1024 MiB）與 MemAvailable 的保守比例檢查。

若原版 reference 的 full simulation 無法安全執行，該 circuit／patterns 組寫入 `skipped-memory`，請降低 patterns 後再比較。工具不會偷偷改用 tiled 原版來宣稱量測了原版 full API，也不會在缺少 baseline 時捏造 speedup。

電路不能僅因名稱相似就視為相同來源；manifest 保留 design／variant／recipe 與 source SHA256。Cost Model 分組切分應以原始 design family 為單位，避免同一 design 的 recipe variants 跨 train/test 洩漏。

## 輸出與驗收

```text
results/compare/<run-id>/
  manifest.json              source／binary hashes、dataset commits、CPUs、commands、reference provenance
  build-provenance.txt       原版 hot sources／compiler／libabc.a／binary 資訊
  timing.csv                 每個 measured repeat 的完整統計
  summary.csv                median／mean／stdev／IQR、speedup、memory ratio
  status.csv                 PASS、skipped、failed 與原因
  mpi_rank_stats.csv          有 MPI variants 時產生
  thread_stats.csv            有 pthread／MPI workers 時產生
  REPORT.md                  此批實測表格、範圍說明與圖表
  figures/                   latency／speedup／memory／throughput，PNG 220 DPI + SVG
  circuits/                  本次 staging 電路、conversion／CEC logs
  cases/                     相同 inputs、ABC reference、各 variant JSONL／metadata／outputs
  source_snapshot/           本次比較相關 source files
```

Input／output matrices、metadata binary 與 staged dataset copies 是可重建產物，已加入 `.gitignore`；不要再次將大型 binary 加進 Git。要分享完整 offline reproduction 時需另行交付這些檔案，或保留原始 dataset 與 manifest 以重建。

Run IDs 必須全新；原始 timing／JSONL 不覆寫，summary／REPORT／figures 是該批衍生產物。舊 `results/mpi/` 的 2,050 次量測沒有被改寫或自動視為已做 ABC differential validation；新驗證只涵蓋本工具實際執行的電路與輸入。

只重建既有統計／報告／圖表，不重新模擬：

```bash
python3 benchmarks/compare_with_abc.py --summarize results/compare/abc-vs-current-20261211
```

測試入口：

```bash
python3 benchmarks/test_abc_comparison.py
```

它會執行原版 packed／scalar、current scalar／packed／SIMD／pthread、MPI，測1／63／64／65／129／1089 patterns、不同 groups／tiles，另外故意破壞 reference 驗證 mismatch 可定位，並確認 sequential input 會被拒絕。結果仍只證明已測輸入的一致性，不是全部可能輸入的形式化等價證明。

## 本機已執行的驗證與範例

- 108 組 differential configurations 通過，另以獨立 Python 公式核對 outputs；涵蓋原版 packed／scalar 與 current／MPI。
- 刻意破壞 reference 時會拒絕，並定位 PO／pattern；weighted／dynamic／guided external-reference、零工作 rank、recycling 關閉與 sequential 拒絕測試通過。
- 正式範例使用 OpenABC i10、i2c 與 EPFL multiplier，patterns=4096／65536，tile=8／64，pthread8、MPI8×1、Hybrid2×4；69 個設定、690 measured repeats，皆與 ABC reference 一致。3 個大 pattern scalar 設定依上限標記 skipped，沒有捏造結果。
- 此範例報告：[REPORT.md](../results/compare/abc-vs-current-20261211/REPORT.md)；原始數據：[timing.csv](../results/compare/abc-vs-current-20261211/timing.csv)。每設定 3 warmups／10 repeats，source snapshots 與 build provenance 均保存。

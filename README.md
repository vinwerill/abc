[![.github/workflows/build-posix.yml](https://github.com/berkeley-abc/abc/actions/workflows/build-posix.yml/badge.svg)](https://github.com/berkeley-abc/abc/actions/workflows/build-posix.yml)
[![.github/workflows/build-windows.yml](https://github.com/berkeley-abc/abc/actions/workflows/build-windows.yml/badge.svg)](https://github.com/berkeley-abc/abc/actions/workflows/build-windows.yml)
[![.github/workflows/build-posix-cmake.yml](https://github.com/berkeley-abc/abc/actions/workflows/build-posix-cmake.yml/badge.svg)](https://github.com/berkeley-abc/abc/actions/workflows/build-posix-cmake.yml)

# ABC: System for Sequential Logic Synthesis and Formal Verification

> 清理註記（2026-12-11）：歷史 `results/` 實驗資料、build logs與編譯產物已清除，這些輸出已加入gitignore。下方指向舊 `results/` 的報告／圖表／CSV／snapshot連結是歷史路徑，目前不可用。[CPU實際修改diff](docs/MPI_CPU_OPTIMIZATION_DIFF.md)已另存為文件。重跑須重建程式，使用frozen-before的對照腳本也須重新準備對應舊版本。

Router／log2校準與門檻實驗的輸出亦已清除；[文字結果與重現方式](docs/MPI_CPU_AUTOTUNE.md)、原始碼及實際diff仍保留。本次清理前後已核對2,716個原始碼／腳本／文件的SHA256一致。可重用的清理工具會拒絕追蹤中的檔案與連結，使用實際副檔名挑選`src`物件檔；檔案逐一移除，目錄只在空的時候移除：

```powershell
.\scripts\clean_generated.ps1          # 僅預覽數量與大小
.\scripts\clean_generated.ps1 -Execute # 執行清理
```

ABC is always changing but the current snapshot is believed to be stable.

## ABC 原版與目前 backend 的可選電路比較

Router／log2的後續實驗與新參數見 [自動校準、快取與門檻實驗](docs/MPI_CPU_AUTOTUNE.md)：新增明確啟用的`autotune`與可調`CpuMinGateWords`。Router中等工作量提高門檻至256K可省去校準；log2大輸入的校準成本在1000次內未攤平。完整數據包含首次request、穩態、實際連跑及變慢的case，不以穩態加速掩蓋啟動成本。

新增比較工具直接呼叫 ABC 原版 `Gia_ManSimPatSimOut()`，與目前 packed／SIMD／pthread／MPI backend 使用同一電路與同一份 input matrix，逐 word 比對輸出，記錄時間、RSS／PSS、throughput、speedup 與資源配置。支援 OpenABC／EPFL 名稱、自訂 `.bench`／`.aig` 路徑與 CSV manifest。

PowerShell 範例：

```powershell
.\scripts\compare_abc.ps1 -ListCircuits -Dataset openabc
.\scripts\compare_abc.ps1 -Circuit openabc:i10,openabc:i2c -Patterns 4096,65536 -Threads 8 -TileWords 8 -MpiConfig 2x4 -RunId compare-selected-001
```

WSL／Linux 範例：

```bash
bash scripts/build_compare.sh --with-mpi
python3 benchmarks/compare_with_abc.py --no-build \
  --circuit openabc:i10 epfl:multiplier --patterns 4096 65536 \
  --threads 8 --tile-words 8 --mpi-config 2x4 --run-id compare-selected-002
```

每次使用新的 run ID，結果存於 `results/compare/<run-id>/`，包含 raw CSV、summary、原版 reference provenance、報告與 PNG／SVG 圖。完整方法、原版 API 定義與測量界線見 [比較指南](docs/MPI_ABC_COMPARISON.md)。舊 `results/mpi/` 的兩批 2,050 次量測沒有被重跑或回填成原版驗證結果；下方 2026-12-08 交接中的待驗證狀態是當時紀錄，新的差異驗證以本工具實際執行範圍為準。

2026-12-11 新增 [多電路瓶頸實驗](docs/MPI_BOTTLENECK_STUDY.md)：10個新電路篩選，再以3個seeds追測log2的tile／thread擴展性與router的平行化／MPI成本，共448組設定、5,620次量測皆與原版一致。[跨批數據與圖表](results/compare/bottleneck-20261211-analysis/MEASURED.md)；重現命令：`bash scripts/run_bottleneck_study.sh <新的prefix>`。WSL硬體cache counters不可用，因此報告區分直接量測與記憶體階層原因的推論。

後續新增 [CPU adaptive 優化與前後實驗](docs/MPI_CPU_OPTIMIZATION.md)：以明確啟用的 `--cpu-policy adaptive`／PowerShell `-CpuPolicy adaptive`，按工作量與working-set目標選擇tile／workers，小工作量直接由呼叫端處理，並在adaptive中啟用caller participation及AVX外層dispatch。預設fixed維持原有執行路徑。[正式前後比較報告](results/optimization/cpu-opt-v2-20261211-analysis/REPORT.md)包含變快、變慢及相對修改前人工調參最佳值的比較；[實際核心diff](results/optimization/cpu-opt-v2-20261211-analysis/core_changes.patch)。v1中斷批次另有明確註記，沒有當成完整通過。

<!-- BEGIN CPU MPI HANDOFF -->
## CPU MPI 模擬器開發與實驗交接

交接日期：2026-12-08。適用對象為接手 CPU optimization、MPI experiments、GPU integration 或實驗報告的開發者。

### 接手時先確認的狀態

目前已新增獨立的 AIG CPU／MPI benchmark backend，完成單節點兩批共 205 組設定、2,050 次 measured repeats。平行版本全部通過與自訂 scalar 的完整輸出比對；小型電路另通過獨立 Python 公式驗證。

**尚未直接與 ABC 原版 simulator 交叉比對。** 現有 `--verify` 的 PASS 表示與新增的 `aigbench::scalar()` 一致，不能寫成「已證明與 ABC 原版完全一致」。這是接手後的第一優先工作。

新增 backend 尚未接入 `abc`、`demo`、`runabc` 的命令流程；執行原本的 ABC executable 不會自動使用新 backend。原本 `giaSimBase.c`／`giaSim.c`、ABC Makefile／CMakeLists.txt 與 GPU 相關程式未因本次實驗修改。

初始 ABC commit 是 `4669be7aff551411bb05fe724389300818625205`。本次新增實作尚未 commit；僅分享原始 repository URL 或該 commit，接手者拿不到新增程式，需一併交付 working-tree 修改，或由維護者整理成可分享的 commit／branch。

### 分享時應包含的檔案

建議在完整 ABC checkout 上分享以下內容，保留目錄結構。只分享 `cpu_backend.hpp` 不足以執行實驗。

| 路徑 | 用途 |
|---|---|
| `include/mpi/cpu_backend.hpp` | 電路表示、scalar、packed／AVX2 kernel、tiling、pthread pool、partition 計算 |
| `src/mpi/mpi_main.cpp` | CPU／MPI 共用入口、通訊、派工、校正、驗證、CPU binding、資源檢查與 telemetry |
| `benchmarks/*.py`、`benchmarks/*.cpp` | 環境檢查、測試、實驗 runner、資料整理、繪圖、報告與 diff 生成 |
| `scripts/*mpi*` | Build、單節點、SLURM／hostfile、多節點 wrappers、驗證與產物稽核 |
| `docs/MPI_*.md` | 交接、實作、修改紀錄、實驗報告、重現指南 |
| `docs/CPU_OPTIMIZATION.md`、`BENCHMARK_REPORT.md`、`REPRODUCIBILITY.md` | CPU 與整體文件入口 |
| `results/mpi/raw/` | 各批不可覆寫的原始 CSV |
| `results/mpi/logs/` | Manifest、commands、JSONL、逐設定紀錄與 source snapshots |
| `results/mpi/summary/`、`figures/`、`changes/` | 衍生統計、PNG／SVG、實際 patches 與檔案清單 |
| `results/mpi/correctness-final/`、`validation/schema2/` | 已執行的 correctness 與後續 regression 證據 |
| `.gitignore` | 新增文件的納管規則與外部測資排除規則 |

建置需保留 ABC 的 `src/aig/miniaig/miniaig.h`、`src/misc/util/abc_namespaces.h` 等原始檔；runner／稽核工具也需要可用的 Git checkout 與記錄中的 commit。不要只打包新目錄後省略整個 ABC 基礎專案。

`benchmarks/epfl/` 是獨立下載且被 ignore 的外部 repository；接收者需要另外取得。`build/mpi/` 是可重新產生的 Linux binary，不應直接視為其他叢集可執行的版本。

### 新環境的最小啟動步驟

以下命令在 Linux／WSL、repository root 執行。目前 backend 以 x86_64 與 GCC-compatible compiler 為目標。

#### 安裝與取得測資

Ubuntu 範例：

```bash
sudo apt-get update
sudo apt-get install build-essential openmpi-bin libopenmpi-dev \
  nlohmann-json3-dev python3-numpy python3-matplotlib numactl
```

叢集優先使用管理員提供的 compiler／MPI modules，避免混用不同 MPI 安裝。可設定 `CXX`、`MPICXX`、`JSON_INCLUDE` 供 build script 使用。

若尚未取得 EPFL：

```bash
git clone --depth 1 https://github.com/lsils/benchmarks.git benchmarks/epfl
git -C benchmarks/epfl rev-parse HEAD
```

本次量測使用 EPFL commit `82d8cc6910419298e713a46644ed59fd3df53038`。重現原始比較前須核對 commit；若 clone 到較新版本，需先取得該記錄版本，不要把不同測資版本混成同一組結果。

#### 建置與小型驗證

```bash
bash scripts/build_mpi.sh
bash scripts/validate_mpi.sh
python3 benchmarks/check_mpi_environment.py

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
python3 benchmarks/test_mpi.py --out "results/mpi/correctness/$stamp"
```

建置產物為：

- `build/mpi/benchmark_cpu`：CPU_ONLY，不連結 MPI。
- `build/mpi/benchmark_mpi`：MPI／Hybrid。

兩者由同一 `mpi_main.cpp` 編譯，共用同一 local kernel。無需為此重新建置整個 ABC 或 `libabc.a`。

`test_mpi.py` 最多同時使用 4 ranks × 2 threads，需有足夠 CPUs；資源不足時先執行下面的小型命令。`check_mpi_environment.py` 會建立新 timestamp 目錄；`test_mpi_delivery.py` 則固定寫入 `results/mpi/validation/schema2/`，要保留舊 regression 證據時應先另存該目錄。

#### 最小 CPU 與 MPI 執行

```bash
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
out="results/mpi/manual/$stamp"
mkdir -p "$out"

./build/mpi/benchmark_cpu \
  --circuit benchmarks/epfl/arithmetic/adder.aig \
  --patterns 1089 --threads 1 --simd packed --tile-words 8 \
  --warmup 0 --repeat 1 --seed 42 --verify \
  --csv "$out/cpu.csv" --json "$out/cpu.jsonl"

mpirun --bind-to none --nooversubscribe -np 2 \
  ./build/mpi/benchmark_mpi \
  --circuit benchmarks/epfl/arithmetic/adder.aig \
  --patterns 1089 --threads 1 --simd packed --tile-words 8 \
  --mpi-schedule static --thread-schedule dynamic \
  --warmup 0 --repeat 1 --seed 42 --verify \
  --csv "$out/mpi.csv" --json "$out/mpi.jsonl"
```

確認 exit code 為 0、JSONL 中 `correctness` 為 `PASS`，再執行大型 benchmark。`packed` 不要求 AVX2，但仍是目前 x86 backend；它不是可跨 ARM／x86 的同一份 executable。

### 執行架構與原版對應

```text
mpi_main.cpp::main()
  → options()
  → read_circuit() → ABC Mini_AigerRead() → 自訂 Circuit
  → 建立 Pool，選擇 packed() 或 avx<G>()，建立 pthread workers
  → scalar() 計算 verification reference
  → 每次 warmup／measured repeat
      → static_round() 或 dynamic_round()
      → Pool::run() → execute() → tile()
      → 依拓樸逐 gate 計算每個 tile
      → gather／reorder／tail mask
      → 全部輸出與 reference 比對
      → rank 0 寫 telemetry
```

| ABC 原版功能 | 新 backend 的對應 |
|---|---|
| `Gia_Man_t`／`Gia_Obj_t` | `Circuit`／`Gate`，是另一組資料結構 |
| `Gia_ManSimSimulateOne()` | `scalar()` 的逐 pattern 模擬概念 |
| `Gia_ManSimPatSimOut()` | `Pool::run()` 與 `Pool::tile()` 的批次模擬 |
| `Gia_ManSimPatAssignInputs()` | `Pool::tile()` 複製該 tile 的 PI |
| `Gia_ManSimPatSimAnd()` | `packed()`／`avx<G>()` 的 AND／complement 運算 |
| `Gia_ManSimPatSimPo()` | `Pool::tile()` 讀取 PO literal、反相與輸出 |

以上是功能對應，沒有把 `Gia_ManSimPatSimOut()` 的呼叫改指向新 backend。真正直接重用的 ABC 元件是 MiniAIG parser。新 backend 目前只接受 normalized combinational binary AIGER；不支援 sequential simulation，也不是 GIA 全部功能的 drop-in replacement。

### Workload 與平行化單位

Pattern 是一組完整 PI assignment。每個 uint64_t 的 64 bits，代表同一條訊號在 64 個不同 patterns 下的值。

- Packed kernel：一次 word AND 處理 64 patterns。
- AVX2：一次向量 AND 處理 4 words，即 256 patterns。
- GROUPS：1／2／4／8 組獨立 SIMD vectors，增加 instruction-level parallelism，不增加 threads 或 ranks。
- pthread：同 rank 的不同 workers 處理不同 tiles；各自持有 intermediate buffer，共用唯讀 circuit。
- MPI：不同 ranks 處理不同 words／tiles；每個 rank 有自己的 circuit metadata 與 local buffers。

`tile_words=8` 表示每個 tile 512 patterns。每個 tile 內的 gates 仍依拓樸順序計算，沒有 gate-level parallel traversal。

Static MPI 將 words 均分成連續範圍；hardware／weighted 依權重以完整 tiles 分配。Dynamic／guided 用 rank 0 作 dedicated master：4 ranks × 2 threads 保留 8 個 slots，但最多只有 6 個 simulation workers。實際有工作的 threads 還可能因 tiles 太少而更少，須查看 thread stats。

### 重要設定與目前建議

| 選項 | 程式預設 | 語意與限制 |
|---|---:|---|
| `--patterns` | 65536 | 有效 pattern 數，支援非 64 倍數 |
| `--threads` | 1 | 每 rank 的 workers；MPI ranks 由 launcher 指定 |
| `--simd` | avx2 | scalar／packed／avx2；AVX2 需 runtime 支援 |
| `--groups` | 4 | 1／2／4／8；group 主 block 需要至少 `4×GROUPS` words |
| `--tile-words` | 64 | 第二批明示設為 8；預設沒有永久改成 8 |
| `--mpi-schedule` | static | static／hardware／weighted／dynamic／guided |
| `--mpi-chunk` | 4 | Dynamic／guided 一次派發的 tiles，不是 patterns |
| `--thread-schedule` | dynamic | static／atomic dynamic queue |
| `--thread-chunk` | 1 | 每次 thread 取得的 tiles |
| `--layout` | rank-major | rank-major／per-pi |
| `--input-distribution` | centralized | distributed 僅適用可重建的 random inputs |
| `--communication` | blocking | nonblocking 立即 Wait，沒有 overlap |
| `--buffer-recycling` | 1 | 同時控制 thread-local 與 communication buffer reuse |
| `--metadata-reuse` | 1 | 預設初始化時 broadcast 一次 |
| `--warmup`／`--repeat` | 3／10 | 正式實驗需記錄實際使用次數 |
| `--seed` | 42 | 輸入由 seed／PI／global word index 決定 |
| `--verify` | 關閉 | 正式比較須明示；檢查自訂 scalar，不是原版 ABC |

Dynamic／guided 至少需要 2 ranks，且目前只支援 blocking rank-major task payload；其他組合會被拒絕。Hardware weights 須每 rank 明示一個正值；weighted 則用獨立 calibration data 量測 throughput。

單節點大 workload 目前可先以 pthread、tile=8 作候選；小 workload 先比較 single-thread。這是測試結果導向的起點，不是所有電路的最佳設定。

Chunk 調參尚未收斂：MPI chunk 測過 1／2／4／8／16／32／64／128；兩層 chunks 測過 MPI 1／4／16 × thread 1／2／4，但這些 sweep 使用 tile=64。第二批 tile=8 沒有完整重做 chunk grid，4／1 仍是比較基準。

當 MPI chunk 大於總 tiles，可能只剩一個 worker 做完全部工作。例如 65,536 patterns、tile=64 只有 16 tiles，chunk=64／128 的低時間不能解讀成平行 load balance 成功。

### 已有實驗與結果

量測環境是單台 WSL Ubuntu、Intel i5-13500H，允許 16 logical CPUs，固定資源實驗使用 `0,2,4,6,8,10,12,14`。這些是 WSL 暴露的虛擬拓樸，不代表已辨識實體 P／E cores；其他機器不可直接照抄 CPU IDs。

| 批次 | 設定數 | Measured repeats | 版本重點 |
|---|---:|---:|---|
| `single-node-20261208-v1` | 123 | 1230 | 初始 sweep，常規設定 tile=64，另有 tiling 對照 |
| `single-node-20261208-tile8` | 82 | 820 | 常規設定改用 tile=8；有 explicit override 的 ablation 仍採自己的 tile |

兩批 CPU header 與 MPI main 的 snapshots 相同；第二批只修改 runner 的 tile override／experiment filtering／manifest。量測結束後才增加 schema2、aggregate memory guard、CLI 組合檢查與 build portability 修正。因此**目前 executable 與當時量測 snapshot 有差異**，但原始結果沒有回填成新版本的量測。

固定 8 logical CPUs、65,536 patterns、AVX2、GROUPS=4、tile=8 的 median request time：

| Circuit | pthread 1×8 | MPI 8×1 | 最低 median 的多 rank Hybrid |
|---|---:|---:|---:|
| adder | 1.0503 ms | 2.1492 ms | 2×4，1.4416 ms |
| bar | 1.0527 ms | 1.6142 ms | 4×2，1.4693 ms |
| multiplier | 3.3356 ms | 6.0420 ms | 2×4，3.9718 ms |

主要結論：

- Bit packing 收益明確；adder、4,096 patterns 的 scalar 3.611 ms → packed 0.105 ms；AVX2 再降至 0.090 ms。
- multiplier、4×2 的 controlled tiling sweep：tile64 22.72 ms → tile8 4.25 ms，約 5.34×；較小 working set 是合理解釋，但沒有 cache counters 證據。
- 大 workload 的 pthread 有加速；固定資源時，這批三個 circuits 的 pthread 都勝過 MPI／Hybrid。
- Buffer recycling 有收益；GROUPS 未取得穩定的普遍收益。tile8 下 G4／G8 的主 group block 不會執行。
- multiplier、4×2、thread dynamic：MPI static 4.15 ms、weighted 4.54 ms、dynamic 6.68 ms、guided 5.34 ms；weighted 還有約 4.29 ms calibration。
- Nonblocking 與 blocking 沒有可辨識的差異，且未做 communication-computation overlap。

詳細資料見 [MPI_BENCHMARK_REPORT.md](docs/MPI_BENCHMARK_REPORT.md)。不同實驗組的硬體負載與量測散布不完全相同，不要用小幅 median 差異宣稱普遍最佳。

### 驗證範圍與資料解讀

#### 現有 correctness 的證據

1. 每次正式 simulation 的完整輸出與 `aigbench::scalar()` 逐 word 比對，包含尾端 mask。
2. `test_mpi.py` 使用獨立 Python 公式，驗證反相、常數、邊界 patterns、零工作 rank 等小型電路。
3. 42 組 MPI 設定各 2 repeats、CPU-only oracle、1,152 個 weighted partition cases 已通過。
4. 後續 schema2／參數與記憶體 guard regression 已通過；原始跨設定／跨批次 output hashes 一致。

尚缺原版 ABC differential test，不能把自訂 scalar 當作已驗證的 ABC 原版基準。

#### Timing 與 memory

- `total_ms`：barrier 後到 input generation／distribution、simulation、gather／reorder、tail mask 完成；取所有 ranks 的最大完整 elapsed time。
- MPI initialization、parse、初始化 broadcast、calibration、oracle、warmups 與寫檔在該次 request timing 外，另行記錄。
- `launcher_wall_s` 包含整個 invocation 的所有 repeats／oracle／啟動成本，不能除以 repeats 當 request latency。
- 各 phase 各自的 max 不能相加當 global wall time；communication ratio 包含最慢 rank 的 MPI wait／idle，不是 NIC 傳輸比例。
- Peak RSS 是 process-lifetime high-water，含 oracle／warmup／calibration；sum of rank peak RSS 不是同時 job peak，shared pages 可能重複計算。另有 current RSS、PSS 與 tracked buffer bytes。
- 舊 schema1 的 `active_compute_workers` 是 configured slots；summary 已從 thread tiles 推導 actual busy threads。Schema2 直接區分兩者，解讀舊 raw 時務必注意。

### 資料位置與版本核對

```text
results/mpi/
  raw/<run-id>/         timing、memory、rank_stats、thread_stats、communication、correctness、hardware CSV
  logs/<run-id>/        manifest、commands、JSONL、source_snapshot、逐設定 Markdown
  summary/<run-id>/     中位數、散布、scaling、best_config 等衍生資料
  figures/<run-id>/     25 種圖表類型的 PNG／SVG；部分圖是 Pending
  changes/             真實 source diffs、file inventory、change manifest
  preflight/           環境與工具檢查
```

每批 manifest 記錄 base Git commit、EPFL commit、source SHA256、CPU mask、實際 command、warmup／repeat 與 launcher time。量測核心有三個檔案的 snapshots：CPU header、MPI main、runner；其他工具沒有每個中間版本的歷史 snapshot，不要自行補造歷史。

收到完整資料後，可執行：

```bash
python3 scripts/verify_mpi_delivery.py
```

此工具只稽核既有資料，不會重跑效能測試；它對兩批固定 run IDs 與樣本數有明示假設，不是未來任意批次的通用 validator。

新增實驗必須使用新 run ID。不要修改舊 raw CSV／JSONL、snapshots 或 manifest 來配合新程式。第一批與第二批的來源 diff 已保存在 changes 目錄。

### 後續工作優先順序

#### 第一優先 與 ABC 原版交叉驗證

建立 differential test，對同一 AIG 與**同一份實際 input buffer**，分別呼叫原版 `Gia_ManSimPatSimOut()` 與新 backend，再逐 PO／pattern 比較所有有效 bits。小電路可另用 `Gia_ManSimSimulateOne()` 交叉檢查。

需核對 PI／PO ordering、word layout、output inversion、constant nodes、尾端 mask；不同 parser 的 internal node IDs 不必相同。僅用相同 random seed 不代表兩邊輸入資料相同。錯誤輸出至少記錄 circuit、pattern index、PO index、expected／actual。

驗收條件為小電路 exhaustive inputs 與 EPFL 多組測資全部一致；對多個 rank／thread／tile 配置重複。這項工作尚未實作，接手者不應沿用目前 PASS 作為已完成證據。

#### 第二優先 在 tile8 下重新調 chunk

固定 circuit、patterns、kernel 與總 CPUs，再測 tile4／8／16、MPI chunks 與 thread chunks。記錄實際有工作 ranks／threads，避免超大 chunks 只派到一個 worker卻被誤判為更好的 parallel scheduling。保留 slower results 與測量散布。

#### 第三優先 真正多節點實驗

先做 2 nodes smoke，再做固定資源比較、strong／weak scaling、static／weighted／dynamic。明列 allocated cores、compute workers、master resources、每 rank hostname／CPU model。big／little／mixed 必須查實際硬體，不可只看 partition 名稱。

#### 後續擴充

double buffering／progress、computing master、throughput-aware adaptive chunks、derived datatypes、NUMA remote memory 與 OpenMP backend 均未完成實測；依研究需要獨立實作、獨立量測。若要讓原本 ABC 指令使用此 backend，還需新增 GIA conversion 與 command hook。

### 單節點與多節點執行入口

#### 單節點新批次

完整 suite 需要至少 8 個可用 logical CPUs：

```bash
bash scripts/mpi_single_node.sh --tile-words 8
```

或只執行指定組別：

```bash
run_id="handoff-$(date -u +%Y%m%dT%H%M%SZ)"
python3 benchmarks/run_mpi_benchmark.py --run-id "$run_id" --tile-words 8 \
  --experiment fixed_resources,strong_scaling_single_node,pattern_crossover
python3 benchmarks/collect_mpi_results.py --run-id "$run_id"
python3 benchmarks/plot_mpi_results.py --run-id "$run_id"
```

Collector 會更新 docs 的主 benchmark report，需保留既有合併報告時先另存。`write_mpi_final_report.py` 是針對兩批既有資料的合併報告生成器，不能未修改就當作新批次通用報告器；它的 `--log-only` 可只更新既有實驗紀錄。

#### SLURM 多節點

在目標叢集重新編譯，先確認 `sinfo`、`srun --mpi=list`、module／MPI ABI 與共享檔案路徑。選定實際 partition／plugin 後，從 repository root 提交：

```bash
: "${PARTITION:?請先設定實際 partition}"
: "${MPI_PLUGIN:?請先設定 srun 支援且相容的 MPI plugin}"
bash scripts/build_mpi.sh
sbatch --partition="$PARTITION" \
  --nodes=2 --ntasks-per-node=1 --cpus-per-task=4 \
  --export="ALL,SUITE=all,MPI_PLUGIN=$MPI_PLUGIN,SIMD=packed,TILE_WORDS=8" \
  scripts/mpi_scalability.sbatch
```

若叢集要求 account，另加實際 `--account`。共享路徑需包含 executable、checkout 與 results；所有節點需相容的 MPI runtime。腳本會記錄 allocation／nodes／affinity，拒絕無 allocation 與明顯超額配置。

既有 allocation 可使用 `run_mpi_static.sh`、`run_mpi_hybrid.sh`、`run_mpi_dynamic.sh`、`run_mpi_weighted.sh`、`run_mpi_strong_scaling.sh`、`run_mpi_weak_scaling.sh`、`run_mpi_memory.sh`、`run_mpi_all.sh`。沒有 SLURM 可用 `mpi_hostfile.sh`，前提為 SSH、hostfile slots、shared path 與授權資源正確。

目前僅完成腳本語法與 allocation guard 測試，**沒有在真實多節點／SLURM 執行**。不能將腳本存在當作 cluster compatibility 或多節點效能已驗證。

### 資源與協作注意事項

- 每個 node 自動分配互不重疊的 rank／thread CPU masks；不足時中止。不要移除檢查來取得 oversubscribed speedup。
- 有 per-rank 1,200 MiB 與 aggregate MemAvailable 65% 的保守估算限制；這不是 OOM 絕對保證，正式測試前另查主機與 allocation memory。
- 保持 MPI_THREAD_FUNNELED：只有初始化 MPI 的主 thread 呼叫 MPI，pthread workers 只做 local compute。
- CLI 預設 verification 關閉；所有正式驗證數據應明示 `--verify`，記錄 memory 是否包含 oracle。
- 新增或調整 CPU kernel 時先跑 correctness，再跑 benchmark；修改主要 source 後使用新 run ID 與新 SHA256，不回寫舊證據。
- GPU 工作者可共用 pattern identity、PI／PO ordering、word layout 與 output contract；目前尚無統一 CPU／GPU runtime dispatcher，勿假定已完成 GPU 整合。

### 文件閱讀順序

1. 本交接文件：狀態、啟動、後續工作。
2. [MPI_IMPLEMENTATION_CHANGES.md](docs/MPI_IMPLEMENTATION_CHANGES.md)：實際檔案／函式修改與 snapshots diff。
3. [MPI_OPTIMIZATION.md](docs/MPI_OPTIMIZATION.md)：資料布局、架構與複雜度。
4. [MPI_BENCHMARK_REPORT.md](docs/MPI_BENCHMARK_REPORT.md)：數據與結論。
5. [MPI_EXPERIMENT_LOG.md](docs/MPI_EXPERIMENT_LOG.md)：各階段變更與實驗紀錄。
6. [MPI_REPRODUCIBILITY.md](docs/MPI_REPRODUCIBILITY.md)：完整 CLI／script 使用方式。

### 可轉交給下一位工作者的任務摘要

> 此專案在 Berkeley ABC checkout 新增了獨立 CPU／MPI AIG simulator。先閱讀 docs/MPI_HANDOFF.md 與 docs/MPI_IMPLEMENTATION_CHANGES.md。現有兩批 205 組設定／2,050 repeats 與自訂 scalar 一致，但尚未直接與原版 ABC simulator 交叉驗證，也尚未真正執行多節點。請先補原版 ABC differential test，再在 tile=8 下調整 chunk，最後於實際叢集執行多節點實驗。保留全部 raw data 與 snapshots；使用新 run ID，記錄 commands、source hashes、硬體與資源；不要將 MPI ranks 當成 nodes、將 configured slots 當成實際 busy workers，或把未實作的 overlap 宣稱為完成。不要改動其他組員的 GPU 程式。
<!-- END CPU MPI HANDOFF -->

## Compiling

To compile the ABC executable, run `make`. To compile ABC as a static library,
run `make libabc.a`.

When ABC is used as a static library, `Abc_Start()` and `Abc_Stop()` are
provided for starting and quitting a single ABC session in the calling
application. A simple demo program (file src/demo.c) shows how to
create a stand-alone program performing DAG-aware AIG rewriting, by calling 
APIs of ABC compiled as a static library.

Independent ABC sessions can run concurrently in different threads on Linux
and macOS. Existing single-threaded applications using `Abc_Start()` and
`Abc_Stop()` continue to work unchanged. Concurrent applications should create
one `Abc_Frame_t` per session with `Abc_FrameCreate()`, execute commands using
that frame, and release it with `Abc_FrameDestroy()`; the same frame must not be
used concurrently by multiple threads. Scoped calls to
`Abc_FrameEnter()`/`Abc_FrameLeave()` establish the current frame when invoking
APIs outside command execution that depend on it. See `src/runabc.c` for
single-threaded and concurrent embedding examples. Some obsolete commands still
use shared process state and are not safe to run in concurrent sessions.

Build and run the single-threaded demo from the repository root with:

```sh
gcc -Wall -O2 -c src/demo.c -o demo.o
g++ -o demo demo.o libabc.a -lm -ldl -lreadline -lpthread
./demo i10.aig
```

Build and run the MiniAIG/MiniLUT embedding example with:

```sh
gcc -Wall -O2 -Isrc -c src/runabc.c -o runabc.o
g++ -o runabc runabc.o libabc.a -lm -ldl -lreadline -lpthread
./runabc i10.aig
./runabc -t 4 i10.aig
```

The last command compares four concurrent sessions with a single-threaded
baseline. If ABC is built with `ABC_USE_NO_READLINE=1`, omit `-lreadline`.
Explicitly single-threaded configurations may disable thread-local frame
selection with `ABC_USE_NO_THREAD_LOCAL=1`.

To run the demo program, give it a file with the logic network in AIGER or BLIF. For example:

    [...] ~/abc> demo i10.aig
    i10          : i/o =  257/  224  lat =    0  and =   2396  lev = 37
    i10          : i/o =  257/  224  lat =    0  and =   1851  lev = 35
    Networks are equivalent.
    Reading =   0.00 sec   Rewriting =   0.18 sec   Verification =   0.41 sec

The same can be produced by running the binary in the command-line mode:

    [...] ~/abc> ./abc
    UC Berkeley, ABC 1.01 (compiled Oct  6 2012 19:05:18)
    abc 01> r i10.aig; b; ps; b; rw -l; rw -lz; b; rw -lz; b; ps; cec
    i10          : i/o =  257/  224  lat =    0  and =   2396  lev = 37
    i10          : i/o =  257/  224  lat =    0  and =   1851  lev = 35
    Networks are equivalent.

or in the batch mode:

    [...] ~/abc> ./abc -c "r i10.aig; b; ps; b; rw -l; rw -lz; b; rw -lz; b; ps; cec"
    ABC command line: "r i10.aig; b; ps; b; rw -l; rw -lz; b; rw -lz; b; ps; cec".
    i10          : i/o =  257/  224  lat =    0  and =   2396  lev = 37
    i10          : i/o =  257/  224  lat =    0  and =   1851  lev = 35
    Networks are equivalent.

### Compiling as C or C++

ABC can be compiled with a C or C++ compiler.

- To compile as C code, use the default Make configuration.
- To compile as C++ in a namespace, run `make ABC_USE_NAMESPACE=xxx`.

### Building a shared library

Build the shared library as position-independent code with:

```sh
make ABC_USE_PIC=1 libabc.so
```

### Building with CMake

ABC also supports CMake builds. The default CMake configuration builds the
executable and regression tests:

```sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## Bug Reporting

Please reproduce bugs and unexpected behavior using the latest version of ABC
available from https://github.com/berkeley-abc/abc.

If the problem persists, provide the following information:

1. ABC version or Git commit.
2. Operating system, distribution, architecture, and compiler version.
3. The exact command line and complete error message.
4. The output of `ldd abc` on Linux, or the corresponding dependency report
   on another platform, when relevant.
5. Versions of relevant tools and libraries.

## Troubleshooting

1. If compilation does not start because of the cyclic dependency check, run
   `find . -type f -exec touch "{}" \;` and rebuild.
2. If readline is unavailable, install its development package or build with
   `make ABC_USE_NO_READLINE=1`.
3. If pthreads are unavailable, build without pthread support using
   `make ABC_USE_NO_PTHREADS=1`. Concurrent embedding requires pthread support.
4. On systems where readline depends on curses, include the appropriate curses
   library in `ABC_READLINE_LIBRARIES`.

The following tutorial is kindly offered by Ana Petkovska from EPFL:
https://www.dropbox.com/s/qrl9svlf0ylxy8p/ABC_GettingStarted.pdf

## Final Remarks

ABC includes CMake-based regression tests, which run in continuous integration
on supported configurations. The suite is not exhaustive, so bug reports
should include a small reproducer whenever possible.

This system is maintained by Alan Mishchenko <alanmi@berkeley.edu>. Consider also 
using ZZ framework developed by Niklas Een: https://bitbucket.org/niklaseen/abc-zz (or https://github.com/berkeley-abc/abc-zz)

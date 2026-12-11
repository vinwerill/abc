# CPU／MPI 實際修改紀錄

2026-12-11 Router／log2後續：`Pool::heuristic()`抽出既有規則並將gate-word門檻參數化；`run_plan()`分離指定設定的執行；`tune()`新增少量候選的暖身、pilot、打亂順序測量、完整輸出核對與選擇；`run()`增加8項FIFO的同Pool plan cache。新增首次request、校準成本、cache hits／calls與候選trace，CPU／MPI與PowerShell入口支援新參數。實際改動：[核心diff](MPI_CPU_AUTOTUNE_DIFF.md)；方法、原版驗證、有效與無效案例：[實驗文件](MPI_CPU_AUTOTUNE.md)。沒有預設啟用autotune或更改128K預設門檻。

2026-12-11 清理後復原：先前PowerShell清理指令的`-LiteralPath`／`-Include`組合未正確限制副檔名，導致`src`原始碼誤刪。2,654個受版本控制檔案已由HEAD復原；尚未提交的`src/mpi/mpi_main.cpp`外部matrix I/O、ABC reference驗證、schema3 RSS與adaptive telemetry依保留的介面與修改紀錄補回。CPU／MPI已重新編譯，新增`benchmarks/test_mpi_file_io.py`以不同於CLI seed的實際inputs及獨立Python公式驗證48個MPI／Hybrid設定、96次repeats，涵蓋兩種policy、四種schedule、tail、zero work、recycling及完整metadata；破壞reference的失敗定位亦通過。歷史source snapshots已清除，不宣稱復原後MPI檔案與歷史量測版本逐byte一致。往後清理應先以`Where-Object`明確核對副檔名；不要依賴上述`-Include`組合。

2026-12-11 後續新增 [CPU adaptive優化](MPI_CPU_OPTIMIZATION.md)：`Pool::run()`按工作量與working-set目標限制effective tile／workers；只有adaptive啟用caller participation與`evaluate_avx<G>()`外層dispatch，預設fixed保留舊路徑。比較工具與MPI增加policy／effective telemetry，新增before／fixed／adaptive對照、ASan／UBSan／TSan交替大小測試。完整[實際diff](../results/optimization/cpu-opt-v2-20261211-analysis/core_changes.patch)與來源快照以正式v2目錄為準；v1 Focus磁碟不足中斷，保留紀錄但不當成完整成功。

2026-12-11 新增 [可選電路原版比較](MPI_ABC_COMPARISON.md)：`compare_worker.cpp` 呼叫原版 GIA simulator API，`compare_with_abc.py` 選電路與共用 binary inputs，`benchmark_io.hpp` 提供矩陣／metadata／mismatch 定位；既有 MPI main 增加 external input/reference/output 選項與 schema3 RSS 定義。原版 `giaSimBase.c`／`giaSim.c` 沒有修改。以下三階段與 diffs 保留 12-08 的實驗版本紀錄，不把新工具變更混成舊 measurements。

## 修改範圍與版本依據

這次是在 ABC repository **新增獨立的 CPU／MPI benchmark backend**，不是直接改寫 ABC 原有模擬器。`src/aig/gia/giaSimBase.c`、`src/aig/gia/giaSim.c`、原本 ABC Makefile／CMakeLists.txt、`src/runabc.c` 均未因本次 MPI 實驗而修改。

原始 HEAD：`4669be7aff551411bb05fe724389300818625205`。新增程式尚未 commit，因此使用實驗 manifest 中的 SHA256 與 source snapshots 辨識實際量測版本，而不是把 HEAD 當成新增程式的版本。

可核對的程式碼差異：

| 階段 | 實際 diff | 解讀方式 |
|---|---|---|
| 第一批新增核心 | [initial_cpu_mpi.patch](../results/mpi/changes/initial_cpu_mpi.patch) | 三個核心檔案由不存在到第一批量測版本的完整內容 |
| tile=8 follow-up | [tile8_followup.patch](../results/mpi/changes/tile8_followup.patch) | 第一批 snapshot 與第二批 snapshot 的真實 unified diff |
| 量測後修正 | [post_measurement_fixes.patch](../results/mpi/changes/post_measurement_fixes.patch) | 第二批 snapshot 到目前核心程式的真實 diff |
| 測試、分析、腳本與文件 | [auxiliary_additions.patch](../results/mpi/changes/auxiliary_additions.patch) | 其他新增檔案目前內容；沒有宣稱保存了每個歷史中間版本 |
| 原有檔案 | [existing_tracked_changes.patch](../results/mpi/changes/existing_tracked_changes.patch) | `.gitignore`／`depends.sh` 相對原始 commit 的 Git diff；若 Git 正規化後無差異，就不產生該檔案的 hunk |

[file_inventory.csv](../results/mpi/changes/file_inventory.csv) 列出檔案；[change_manifest.json](../results/mpi/changes/change_manifest.json) 保存 snapshot 驗證與 SHA256。實驗當時只有 CPU header、MPI main、benchmark runner 三個檔案有逐批 snapshot；無法從未保存的版本憑空產生其他檔案的歷史 diff。

`depends.sh` 是先前 README build 的 CRLF→LF 環境處理；Git 經換行正規化後可能沒有文字 diff，不能把這項處理當成演算法修改。

## 階段 A：第一批實驗前新增的核心

第一批 `single-node-20261208-v1`：123 組設定、1,230 次 measured repeats。

### A1. 新增 CPU 電路表示、輸入生成與 scalar baseline

檔案：[include/mpi/cpu_backend.hpp](../include/mpi/cpu_backend.hpp)

| 函式／型別 | 實際新增內容 | 目的與語意 |
|---|---|---|
| `Gate`、`Circuit` | 儲存 gate id、兩個 fanin literals、PI IDs、PO literals、depth／max level width | Read-only circuit metadata 可由多個 workers 共用，並可序列化給 MPI |
| `read_circuit()` | 呼叫既有 `Mini_AigerRead()`；轉成 POD arrays，檢查 combinational binary AIGER、拓樸順序，計算電路統計 | 重用 ABC parser；沒有另行修改 `giaAiger.c` |
| `mix()`、`input_word()`、`generate()` | seed、PI index、global word index 決定每個 uint64_t input word | 不使用 seed+rank；不同 rank 數／輸入分配方法仍生成相同測資 |
| `scalar()` | 每個 bit 作為一個 pattern，逐 gate 使用 byte 值計算全部輸出 | 作為完整 correctness oracle，不只做 hash 抽樣 |
| `mask_tail()` | 對最後 word 中超出 pattern_count 的 bits 清零 | 支援非 64 倍數 patterns |

### A2. 新增 packed／AVX2／GROUPS kernel

同檔案中的 `packed()`、`avx<G>()`、`select_kernel()`：

- `packed()` 一次 uint64_t AND 計算 64 patterns；使用 `no-tree-vectorize` 區分 packed 與 SIMD baseline。
- `avx<G>()` 用 AVX2 每向量處理 4 words；G=1／2／4／8 產生不同編譯期 specialization，包含 group block、剩餘完整向量與 scalar tail。
- `select_kernel()` 依 `--simd`、`--groups` 選擇函式，檢查 AVX2 支援；沒有以全域 `-march=native` 編譯。
- 反相 fanin 使用全 0／全 1 mask 進行 XOR；維持 AIG complemented-edge 語意。

實際程式片段（摘錄；完整內容見第一批 diff）：

```cpp
// scalar(): 一個 bit／pattern
v[g.id] = (v[g.a>>1] ^ (g.a&1)) & (v[g.b>>1] ^ (g.b&1));

// packed(): 一個 uint64_t／64 patterns
for (size_t w=0; w<n; ++w)
    d[w] = (a[w]^ca) & (b[w]^cb);
```

這是新增兩條可選計算路徑，不是先修改 `giaSimBase.c` 再把其修改叫作 baseline。GROUPS=4／8 需要至少 16／32 words 才進入主要 group block；tile=8 時走 fallback AVX2 loop，不能宣稱當時 GROUPS=4 主 block 生效。

### A3. 新增 tiling、persistent pthread pool 與 buffer recycling

同檔案中的 `Worker`、`Pool`：

| 函式 | 實際做法 |
|---|---|
| `Pool` constructor／`entry()` | 初始化時建立 pthreads；condition variable 等待 generation 改變；每輪 simulation 不重建 threads |
| `Pool::run()` | 配置 local output，發布新工作，等待所有 workers 完成；單執行緒直接執行 |
| `Pool::execute()` | static 連續 tile ranges，或用 atomic `fetch_add(thread_chunk)` 取得動態工作 |
| `Pool::tile()` | 只配置當前 tile 的 `nodes × n` intermediate values，填 PI、依拓樸執行 gates，再寫回該 tile 的 outputs |
| `Pool::tile()` recycling 分支 | 開啟時保留 vector capacity；關閉時每個 tile 後釋放 buffer |
| `allowed_cpus()`、`bind_cpu()` | 取得原始允許的 CPU mask 並設定 pthread affinity |

實際 buffer 索引是 `values[node_id * n + tile_word]`，其中 n 是該 tile 的有效 words，而不是全域 nWords。各 worker 的 buffer 由自己 resize／first-touch，彼此不共用 intermediate values。

### A4. 新增 MPI 分配與執行路徑

檔案：[src/mpi/mpi_main.cpp](../src/mpi/mpi_main.cpp)

| 函式 | 實際新增內容 |
|---|---|
| `main()` | MPI_THREAD_FUNNELED 初始化；rank 0 讀 circuit；setup／warmup／repeats／完整 scalar verification；CPU_ONLY 編譯分支不連結 MPI |
| `broadcast_array()`、`broadcast_circuit()` | 傳送 counts 與 POD arrays，沒有傳送 vector 物件／pointer；大型 array 分批 broadcast |
| `rank_cpus()` | 在每台 node 的 shared communicator 收集 cpusets，分配互不重疊的 logical CPUs，拒絕不足的配置 |
| `static_round()` | 各 rank 持有不同 word ranges；接收／重建 local inputs，呼叫同一 `Pool::run()`，再收集 local outputs |
| `per_pi_transfer()` | 逐 PI Scatterv／逐 PO Gatherv；以不超過 INT_MAX 的 global windows 防止 count／displacement overflow |
| `send_words()` | Dynamic payload 過大時切成多段 MPI_Send／Recv |
| `dynamic_round()` | rank 0 dedicated master，worker REQUEST、master ASSIGN、worker RESULT、master TERMINATE；ANY_SOURCE 收結果，檢查 inflight metadata 與重複／遺漏 tiles |
| `gather_json()`、`emit()`、`write_csv()` | rank 0 統一收集 telemetry 與寫檔，避免 ranks 同時寫相同 CSV |
| `memory()`、`max_time()` | 每 rank RSS／PSS／peak RSS；整體時間取完整 elapsed 的 rank maximum |

分配函式位於 CPU header：

- `equal_partition()`：quotient／remainder prefix sum，避免 `nWords * rank` 乘法溢位，允許零 words rank。
- `weighted_partition()`：以 tile 為單位，largest-remainder 分配後轉成連續 word ranges；最後不完整 tile 仍完整覆蓋。
- `main()` 的 weighted 分支：不同 seed 的獨立 calibration、2 次 warmup + 5 次量測，以 Allgather 收集 throughput；hardware 權重則由 `--weights` 明示。

### A5. 新增 communication 對照與 CLI 開關

實際支援的控制項包括 `--simd`、`--groups`、`--tile-words`、MPI／thread schedule 與 chunk、layout、input distribution、communication API、metadata reuse 與 buffer recycling。

- Rank-major：root 將各 rank 的 PI ranges pack 成連續 buffer，Scatterv；Gather 後 reorder 為 PO-major。
- Per-PI：逐列傳送，省去 rank-major packing；大 count 時也作為 fallback。
- Distributed generation：rank 以 global word index 自行生成 local input，省去可重建測資的 input scatter。
- Metadata reuse：預設只初始化 broadcast 一次；關閉時每次 measured round 重新 broadcast。
- Nonblocking：Iscatterv／Igatherv 後立即 Wait；沒有 double buffering 或 overlap。
- Recycling 開關同時影響 thread-local 與 communication buffers；本次沒有完全隔離這兩種 allocation 的效益。

### A6. 新增 benchmark runner 與測試

檔案：[benchmarks/run_mpi_benchmark.py](../benchmarks/run_mpi_benchmark.py)

- `cases()` 建立 fixed-resource、strong／weak scaling、crossover、scheduling、chunks、communication、reuse、GROUPS、tiling、ablation 與 CPU baseline 設定。
- `available_cpus()` 在 WSL 暴露拓樸中選 8 個 logical CPUs；不是辨識實體 P／E cores。
- `main()` 固定 seed 並隨機化設定順序，執行 CPU 或 mpirun，檢查 cpusets 不重疊、全部 correctness PASS，記錄 command／launcher wall／source SHA256。
- `ingest()`、`append_csv()` 每完成一個設定，就追加 timing／memory／rank／thread／communication／correctness／hardware CSV；同時追加逐設定 Markdown。

驗證程式另新增：

| 檔案 | 實際驗證內容 |
|---|---|
| `benchmarks/test_mpi.py` | `fixture()` 產生小 AIG；`expected()` 以獨立 Python 公式驗證所有輸出 hash；42 種設定各 2 repeats + CPU-only |
| `benchmarks/test_mpi_partition.cpp` | 1,152 個 weighted cases、接近 size_t 上限的 equal partition |
| `benchmarks/mpi_environment_probe.cpp` | MPI／pthread／AVX2、65 patterns、零工作 rank 的環境 smoke test；不是效能測試 |
| `benchmarks/check_mpi_environment.py` | 工具版本、CPU／NUMA、磁碟、RSS／PSS、繪圖輸出與 smoke logs |

沒有為每個 kernel、GROUPS 或 schedule 各保存一份不同的 C++ source；它們是同一 backend 的 CLI／template 分支。各設定實際採用哪條路徑以 manifest／CSV 為準。

## 階段 B：第二批 tile=8 真正改了什麼

第二批 `single-node-20261208-tile8`：82 組設定、820 次 measured repeats。

**兩批 `cpu_backend.hpp` 與 `mpi_main.cpp` 的 snapshot SHA256 完全相同。第二批沒有重寫 SIMD、pthread 或 MPI kernel。** 在三個有保存 snapshot 的 benchmark 核心檔案中，實際 source 修改只在 runner：

```diff
+ parser.add_argument('--tile-words', type=int, default=64, ...)
- jobs = [job for job in jobs if job['experiment'] == args.experiment]
+ selected = args.experiment.split(',')
+ jobs = [job for job in jobs if job['experiment'] in selected]
- 'tile_words': 64
+ 'tile_words': args.tile_words
```

同時在 manifest 記錄 `default_tile_words`。上方是從真實 diff 節錄的重點，完整行與 context 見 [tile8_followup.patch](../results/mpi/changes/tile8_followup.patch)。

實際執行參數：

```bash
python3 benchmarks/run_mpi_benchmark.py \
  --run-id single-node-20261208-tile8 --tile-words 8 \
  --experiment fixed_resources,strong_scaling_single_node,pattern_crossover,hierarchical_scheduling,groups,ablation
```

這是既有 tiling 實作的參數追查：將預設 tile 從 64 改為這批執行時的 8，減少 worker intermediate working set。沒有把程式內的 `Config::tile` 或 runner 的預設值永久改成 8；它們仍是 64。memory_tiling／without_tiling 等有明示 override 的設定仍採自己的 tile 值，不能把第二批所有 rows 都稱作 tile=8。

## 階段 C：兩批量測結束後的實際修正

以下變更不在兩批效能量測的核心 snapshot 內；只做對應 regression／artifact checks，沒有宣稱使用修正後 executable 重跑 2,050 次。

| 檔案／函式 | 修改前 | 修改後 | 驗證與影響 |
|---|---|---|---|
| `cpu_backend.hpp::options()` | dynamic／guided 搭配 nonblocking 或 per-pi 仍可能接受參數，但 task path 固定使用 blocking rank-major | 不支援的組合立即報錯 | `test_mpi_delivery.py` 驗證拒絕；避免輸出與實際路徑不符 |
| `mpi_main.cpp::check_node_memory()`、`main()` | 只有 per-rank 1,200 MiB 保守 cap | 新增每 node aggregate estimate，額外預留每 rank 64 MiB；不能超過 MemAvailable 65% | 在配置大型 buffer 前執行；新增 estimate telemetry；不是 kernel 加速 |
| `mpi_main.cpp::main()` telemetry | `active_compute_workers` 實際寫入 configured compute slots | schema=2；分列 configured slots、實際有 tiles 的 threads、active ranks | 4 種 schedule 的 schema2 regression 通過；tiny workload 不再把空閒 workers 算成 active |
| `collect_mpi_results.py::main()` | summary 延用舊 raw 的欄位語意 | 從 `thread_stats.csv` 的 tiles 推導 `actual_busy_threads_median`，另存 configured 值 | 原始 CSV／JSONL 保留；只有 derived summaries 修正語意 |
| `build_mpi.sh` | 固定 g++／mpicxx，且只找 `/usr/include/nlohmann/json.hpp` | 支援 CXX／MPICXX／JSON_INCLUDE，透過 compiler 檢查 header | 改善叢集 module／非系統 include 使用方式；不是效能證據 |
| `collect_mpi_results.py::report()`、`plot_mpi_results.py` | 報告／圖表文案偏向單節點；scaling 只選 single-node 分組 | 增加 cluster 分組與文案處理 | 為未來實際叢集結果服務；未假稱已跑多節點 |

這些核心差異可直接讀 [post_measurement_fixes.patch](../results/mpi/changes/post_measurement_fixes.patch)。Telemetry 修正前後的實際關鍵行：

```cpp
row["configured_compute_workers"] = row["active_compute_workers"];
size_t busy_threads = 0;
for (auto& r : all)
    for (auto& thread : r["thread_stats"])
        if (thread["tiles"].get<size_t>()) ++busy_threads;
row["active_compute_workers"] = busy_threads;
```

新增 `benchmarks/test_mpi_delivery.py` 驗證 schema2、實際工作 threads、尾端 pattern counts、unsupported combinations、oversized-memory rejection；`scripts/verify_mpi_delivery.py` 檢查 raw samples 數量、snapshot hashes、圖檔存在與跨設定／跨批次輸出身份一致。

## 分析工具、建置與多節點腳本

| 檔案 | 實際新增／修改內容 | 驗證狀態 |
|---|---|---|
| `benchmarks/collect_mpi_results.py` | 由 raw CSV 產生 summary、median／mean／stdev／IQR、scaling 指標，匯入 cluster JSONL | 已處理兩批本機資料 |
| `benchmarks/plot_mpi_results.py` | 25 種圖表類型，輸出 PNG／SVG，缺資料標 Pending | 已產生兩批圖表 |
| `benchmarks/write_mpi_final_report.py` | 合併兩批實驗報告與紀錄；本次再補入逐階段實際修改 | 已重新產生紀錄；不執行 benchmark |
| `scripts/build_mpi.sh` | 同一 main 分別用 g++／CPU_ONLY 和 mpicxx 建置兩個 binary | 已編譯與執行 |
| `scripts/mpi_single_node.sh` | build → correctness → benchmark → collect → plot | 其中各步驟已在本機執行 |
| `scripts/mpi_multi_node.sh`、`mpi_scalability.sbatch` | allocation／plugin／資源檢查，node hardware probe，strong／weak 與 scheduling，rank 0 寫檔，sacct 紀錄 | 語法與無 allocation 拒絕測試；未在真實叢集執行 |
| `scripts/run_mpi_{static,hybrid,dynamic,weighted,strong_scaling,weak_scaling,memory,all}.sh` | 將指定 suite 傳入共用 multi-node script | wrapper 語法檢查；不是八套不同 kernel |
| `scripts/mpi_hostfile.sh` | 無 SLURM 時以 hostfile／SSH／shared path 啟動 mpirun | 語法檢查；未跨主機實測 |
| `scripts/validate_mpi.sh` | shell／Python syntax、partition tests、allocation guard | 已通過 |
| `.gitignore` | 允許指定 MPI／CPU Markdown 文件納入版本管理，排除外部 EPFL checkout 與 probe binary | 檔案狀態檢查 |
| `depends.sh` | 先前依 README build 時調整 CRLF→LF | 發生於 MPI 工作之前，不列為 MPI optimization |

## 本次補紀錄本身的修改

- 新增本文件與 `benchmarks/document_mpi_changes.py`，以 snapshots 生成實際 diffs／inventory／hash 驗證。
- 更新 `benchmarks/write_mpi_final_report.py`，讓兩批 `Implementation Changes` 不再使用同一段泛稱，並保留量測後修正區段；提供 `--log-only`，可只重建實驗紀錄。
- 更新 `MPI_EXPERIMENT_LOG.md` 與 `MPI_OPTIMIZATION.md` 的修改導覽。
- 這一輪不修改 CPU／MPI 算法、benchmark 原始 CSV、JSONL 或 snapshots，也不重跑效能實驗。

重建程式差異與紀錄：

```bash
python3 benchmarks/write_mpi_final_report.py --log-only
python3 benchmarks/document_mpi_changes.py
```

# MPI Optimization

逐檔、逐函式的實際新增／修改與 before/after diff，見 [MPI_IMPLEMENTATION_CHANGES.md](MPI_IMPLEMENTATION_CHANGES.md)。兩批量測之間 CPU／MPI 核心相同，tile=8 follow-up 只修改 runner 的參數控制；量測後修正另行列出，不混作當時的效能版本。

## 實作範圍

原 checkout 為 Berkeley ABC，沒有獨立的 CPU benchmark backend。本次新增 `include/mpi/cpu_backend.hpp`，使用既有 `Mini_AigerRead()` 讀取 binary AIGER，並參考 `giaSimBase.c` 的 AND／complement 語意與 node-major layout。ABC 原本的 CPU implementations 與 GPU 相關程式未修改。

實驗程式為 `src/mpi/mpi_main.cpp`：使用 `CPU_ONLY` 編譯時完全不連結 MPI，作為 single-thread／pthread baseline；一般編譯則提供 MPI／Hybrid。兩者共用完全相同的 local kernel 與 pthread pool。

## 共用 CPU Backend

- Scalar：`scalar()` 逐 pattern／gate 求值，作為完整 oracle；輸出不是只抽樣或比較 hash。
- Bit packing：一個 uint64_t 同時計算 64 patterns，`packed()` 禁止 compiler 自動 vectorization，作為可區分的 packed baseline。
- SIMD：`avx<G>()` 以 AVX2 每向量處理 4 words；GROUPS=1／2／4／8 為編譯期 specialization，先讀入獨立 SIMD groups 再計算／寫回，包含尾端 scalar cleanup。使用 function target，沒有全域 `-march=native`。
- Pattern tiling：每個 worker 只持有 `nodes × tile_words` intermediate buffer，gate 依拓樸順序遍歷。
- pthread：`Pool` 在 rank 初始化時建立 workers，各次 simulation／MPI task 重用。支援 contiguous static 與 atomic dynamic queue；只有主 thread 呼叫 MPI。
- Buffer recycling：可關閉以測量每個 tile 釋放 buffer 的影響；預設保留 capacity。thread 自己 resize／first-touch 本身的 intermediate buffer。
- CPU binding：`rank_cpus()` 先在 shared-node communicator 收集各 rank 原始 cpuset，再分配互不重疊的 CPUs；worker 綁定自己的 CPU。超過可用資源則中止，不 oversubscribe。

核心運算：

```cpp
// Scalar concept: once per pattern
v[g.id] = (v[g.a >> 1] ^ (g.a & 1)) & (v[g.b >> 1] ^ (g.b & 1));

// Packed concept: 64 patterns per word; SIMD extends this word loop
dst[w] = (a[w] ^ complement_mask_a) & (b[w] ^ complement_mask_b);
```

## 各 MPI 版本

| 版本 | Motivation／Previous Bottleneck | Strategy／Modified Functions | 狀態 |
|---|---|---|---|
| M0 | 建立可比較且不帶 MPI runtime 的 baseline | `scalar`、`packed`、`avx<G>`、`Pool`；CPU_ONLY binary | 已實測 scalar／packed／SIMD／pthread、MPI 1 rank |
| M1 | 單機無法跨 process 分配 patterns | `equal_partition`、`broadcast_circuit`、`static_round` | 已實測 |
| M2.1 | 避免每次傳送相同 circuit | 初始化 broadcast；`--metadata-reuse 0` 可重傳作對照 | 已實測 |
| M2.2 | 重複 allocation 與 pack buffers | `Buffers` 重用 input／output／send／receive；`--buffer-recycling` | 已實測 |
| M2.3 | Centralized generation／scatter 可能成為瓶頸 | `input_word(seed, pi, global_word)`；rank 可重建固定身份輸入 | 已實測；只適用可重建輸入 |
| M2.4 | Node-major ranges 不連續 | rank-major pack/unpack vs per-PI Scatter／per-PO Gather | 兩種已實測；derived datatype Pending |
| M3 | 在 rank 內使用多 CPU | `Pool::run`、`rank_cpus`；MPI_THREAD_FUNNELED | 已實測 |
| M4 | 均分在不同速度 ranks 可能不平衡 | 獨立 calibration + Allgather；`weighted_partition` largest remainder | 同機已實測；真實異質節點 Pending |
| M5.1 | 動態取得 tiles 降低尾端不平衡 | `dynamic_round` dedicated master，ANY_SOURCE，REQUEST／ASSIGN／RESULT／TERMINATE | 已實測 |
| M5.2 | Dedicated master 保留資源未做計算 | Computing master | 未實作／未測 |
| M5.3 | 固定 chunks 的通訊／尾端折衷 | guided chunk 依 remaining tiles 縮小 | Guided 已測；throughput-aware Pending |
| M6 | 跨 rank 與 rank 內兩層分配 | static／weighted／dynamic × pthread static／dynamic | 已實測；另含 hardware／guided |
| M7.1 | 比較 nonblocking collective API 開銷 | Iscatterv／Igatherv + 立即 Wait | 已實測；不能宣稱 overlap |
| M7.2 | 以雙緩衝重疊資料傳輸與計算 | Double buffering／progress | 未實作／未測 |
| M8 | NUMA locality | cpuset binding／worker first-touch 已做 | Remote NUMA comparison 不適用單 domain |

## Data Distribution 與 Communication Pattern

Circuit 是 POD gate array（id、fanin literals）及 PI IDs／PO literals，沒有傳送 vector 物件或內部指標。Rank 0 parse 後廣播，預設整個 invocation 只做一次。

M1 equal partition 使用 quotient／remainder prefix sum，避免 `nWords * rank` overflow；每個 word 恰好一次。Weighted 使用完整 tile 做 largest-remainder 分配，最後一個 tile 可不完整；連續區間加總必等於 total words。

Rank-major layout 將每個 rank 的所有 PI word ranges pack 成連續傳輸區，Scatterv 後各 rank 內仍是 PI-major；輸出 Gather 後再 reorder 回 PO-major。Per-PI 方法直接逐個 PI／PO 傳送，無需 rank-major temporary buffer。

Count／displacement 若不能以 int 表示，static transfer 退回 per-PI windowed transfer，每個 global window 不超過 INT_MAX。Circuit broadcast 與 dynamic payload 也分批；uint64_t 使用 MPI_UINT64_T。

Dynamic 任務包含 task_id／start_word／word_count／tile_count。Master 檢查回傳 metadata 與 inflight task 一致，並用 seen tiles 檢查遺漏／重複。所有 worker 都收到 TERMINATE；rank 多於 tiles 的情況已驗證。

```mermaid
flowchart LR
    R0[Rank 0 parse and broadcast circuit] --> S[Pack input ranges]
    S --> A[Rank 0 words range]
    S --> B[Rank 1 words range]
    S --> C[Other rank ranges or zero work]
    A --> G[Gather output and reorder]
    B --> G
    C --> G
    G --> V[Full scalar comparison]
```

```mermaid
flowchart TD
    MPI[MPI rank: local pattern range] --> Pool[Persistent pthread pool]
    Pool --> T0[Worker 0: private tiled buffer]
    Pool --> T1[Worker 1: private tiled buffer]
    Pool --> TN[Other workers]
    T0 --> K[Shared read-only circuit / same SIMD kernel]
    T1 --> K
    TN --> K
```

```mermaid
sequenceDiagram
    participant Master as Rank 0 dedicated master
    participant Worker as Worker rank
    Worker->>Master: REQUEST
    Master->>Worker: ASSIGN task metadata and optional input
    Worker->>Worker: pthread local simulation
    Worker->>Master: RESULT metadata and packed outputs
    Worker->>Master: REQUEST next work
    Master->>Worker: TERMINATE when queue is empty
```

```mermaid
flowchart LR
    C[Independent calibration data] --> T[Local measured throughput]
    T --> A[Allgather weights]
    A --> L[Largest remainder tile allocation]
    L --> P[Contiguous ranges]
    P --> S[Same static scatter / simulate / gather]
```

```mermaid
flowchart LR
    P[Pending design only] --> B0[Buffer A: batch k compute]
    P --> B1[Buffer B: batch k plus 1 receive]
    B0 --> W[Wait / test requests before buffer reuse]
    B1 --> W
```

最後一張圖是尚未實作的設計示意，沒有對應的 overlap benchmark 數據。

## Complexity 與 Memory Layout

令 G=gate count、N=node count、I=PI count、O=PO count、W=packed words、T=tile words、H=threads/rank、R=ranks。

- Scalar oracle：time O(G×64W)，working bytes O(N+(I+O)W)。
- Packed local compute：time O(G×W_local)；SIMD 減少 instruction 數，沒有改變漸近複雜度。
- Tiled intermediate：O(N×T×H)，無需每個 rank 配置 N×W global intermediates。
- Local input/output：O((I+O)×W_local)；rank 0 的 centralized input／output／oracle 仍為 O((I+O)W)。
- Rank-major temporary buffers：root 額外 O((I+O)W)；per-PI layout 可省去這些 buffers。
- Circuit replication：aggregate O(R×G) metadata。
- Dynamic tasks 數量約 ceil(ceil(W/T)/chunk)，每個 task 帶固定 metadata 及需要的 input/output。

## Correctness 與實驗證據

`benchmarks/test_mpi.py` 包含反相 fanin、反相 output、constant 0／1、不同 GROUPS／tile／layout／input generation／recycling／collective API，以及 1／63／64／65／129／1089 patterns。42 個 MPI 設定各跑兩次，加上 CPU-only，通過獨立 Python formula/hash oracle。程式內則完整逐 word 比對 scalar output。

`benchmarks/test_mpi_partition.cpp` 通過 1,152 個 weighted partition cases，以及接近 size_t 上限的 equal-partition overflow checks。

正式數據與性能分析見 [MPI_BENCHMARK_REPORT.md](MPI_BENCHMARK_REPORT.md)，逐設定記錄見 results/mpi/logs 各批次 EXPERIMENT_LOG.md。未測的機制不以示意圖、API 名稱或理論推論替代數據。

## Limitations

本次只有 WSL 單節點，CPU 頻率／主機背景負載／虛擬化與記憶體壓力會影響短時間量測。固定 seed、固定 cpuset、隨機化設定順序及重複量測不能完全消除系統噪音。沒有測到 NIC bytes、cache misses 或實體 big／little 差異。

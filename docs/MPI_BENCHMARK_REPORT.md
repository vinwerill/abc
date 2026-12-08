# CPU／MPI 單節點實驗報告

已完成兩批共 **205 組設定、2,050 次 measured repeats**；每組 3 warmups、10 repeats，所有輸出完整比對 scalar，全部 PASS。另有 42 組 MPI 邊界設定各執行兩次、CPU-only 的獨立 Python oracle，以及 1,152 個 weighted partition 測試。

環境：單台 WSL Ubuntu／Intel i5-13500H，固定使用 logical CPU IDs `0,2,4,6,8,10,12,14`。這是 WSL 暴露的 virtual topology，不能當作實體 P／E core mapping 或多節點結果。

## 相同 8 個 logical CPUs 的結果

65,536 patterns、AVX2、GROUPS=4、tile=8；採 median request time：

| Circuit | pthread 1×8 (ms) | MPI 8×1 (ms) | 最佳多 rank Hybrid | Hybrid (ms) | MPI 8×1 API time (%) |
|---|---|---|---|---|---|
| adder | 1.0503 | 2.1492 | 2×4 | 1.4416 | 36.7929 |
| bar | 1.0527 | 1.6142 | 4×2 | 1.4693 | 30.5122 |
| multiplier | 3.3356 | 6.0420 | 2×4 | 3.9718 | 19.3125 |

「多 rank Hybrid」限定 rank count >1；另測了 MPI runtime 包裝 pthread 的 1×8。單機 pthread 在以上三個 circuits 均較快。

![固定資源執行時間](../results/mpi/figures/single-node-20261208-tile8/01_execution_time.png)

## 實驗問題的答案

1. **MPI 是否比 pthread 快？** 本批固定 8 CPUs、65,536 patterns、tile=8 的三個 circuits 都沒有；見上表。
2. **Hybrid 是否比 MPI-only 快？** multiplier 的多 rank Hybrid 2×4 是 3.9718 ms，比 MPI 8×1 的 6.0420 ms 快 1.52 倍，但仍慢於 pthread 3.3356 ms。
3. **最佳 rank count？** 不同 circuit／資源定義不同。固定 8 CPUs 的整體最佳都是 pthread-only；若限於真正多 rank Hybrid，候選如下表。純 MPI 的獨立 strong-scaling sweep 中，adder 最低 median 為 2 ranks、multiplier 為 8 ranks，不能直接外推成全域最優。
4. **最佳 threads/rank？** 固定資源的整體最佳為不使用 MPI 的 8 pthreads；MPI 候選的 rank/thread 組合依 circuit 而異。
5. **Communication 比例？** 上表為最慢 elapsed rank 的 MPI API time，multiplier 8×1 約 19.31%。包含 blocking wait／idle，並非純網路傳輸時間。
6. **MPI 是否增加記憶體？** 增加 sum of rank process-lifetime peak RSS；注意 shared pages 可能重複計算，這不是同時 job peak。
7. **Dynamic 是否有效？** multiplier 4×2、pthread dynamic 時，static 4.1528 ms、dynamic 6.6850 ms。LBE 從 0.851 變成 0.975，但總時間反而較長；dedicated master 只留下 6 compute workers。
8. **Weighted 是否優於 Dynamic？** 相同 4×2／thread dynamic 下，weighted 4.5412 ms 較 dynamic 快，但仍慢於 static，且另有 4.2915 ms 的 calibration setup；不能只看 request time 忽略校正。
9. **GROUPS 是否仍有收益？** 未得到可泛化的穩定收益；tile=8 時 GROUPS=4／8 的主要 unrolled group block 不會執行（需要至少 16／32 words），改走 fallback AVX2 loop。微小差異不能當成 group parallelism 已生效的證據。
10. **哪些 circuit／pattern 適合 MPI？** 較大的 multiplier 在 tile=8 的 MPI rank scaling 有加速，但本機仍未超越 pthread-only；adder 的 64–1,048,576 patterns sweep 中 MPI 8×1 未勝過 single-thread。Hybrid 在最大 adder case 勝過 single-thread，仍慢於 pthread。尚未對 multiplier 做完整 pattern crossover，不能聲稱已找到通用門檻。
11. **big／little／mixed 有何差異？** 未執行：無真實異質叢集與 allocation。
12. **是否值得整合最終 CPU backend？** 保留為可選 distributed backend 與研究介面；目前單節點預設優先 pthread／適當 tile，小 workload 優先 single-thread。不能從本機結果宣稱 MPI 為預設最快。
13. **哪些尚未執行？** 真正多節點／異質節點／SLURM 相容性／NUMA remote-memory／NIC counters；derived datatype、double-buffer overlap、computing master、throughput-aware dynamic chunk 未實作或未測。

## 記憶體比較

| Circuit | pthread sum peak RSS (MiB) | MPI 8×1 sum peak RSS (MiB) | 多 rank Hybrid sum peak RSS (MiB) |
|---|---|---|---|
| adder | 23.1406 | 174.7422 | 51.3203 |
| bar | 22.8906 | 173.0391 | 89.7930 |
| multiplier | 23.0469 | 186.8906 | 61.5586 |

Peak RSS 包含 oracle、calibration 與 warmup；每 rank current RSS、PSS、buffer bytes 另存 raw/memory.csv。不能把 sum of per-rank lifetime peaks 當成同時 job-memory peak。

## Tile-size 追查

第一批固定 multiplier、4 ranks×2 threads，只改 tile words：

| Tile words | Median total (ms) | Sum rank peak RSS (MiB) |
|---|---|---|
| 8 | 4.2516 | 102.9062 |
| 32 | 22.6632 | 142.9180 |
| 64 | 22.7216 | 196.3164 |
| 128 | 21.7995 | 303.5781 |

同批 controlled sweep 中 tile=8 約快 5.34 倍。較小 intermediate working set 可能改善 cache locality；未取得 cache hardware counters，因此這是與資料相符的解釋，並非 cache-miss 的直接量測。第二批另開新資料目錄驗證 tile=8，未覆蓋第一批。

## GROUPS 與 Scheduling

| GROUPS | Tile words | Median total (ms) |
|---|---|---|
| 1 | 8 | 4.2964 |
| 2 | 8 | 5.6662 |
| 4 | 8 | 4.1277 |
| 8 | 8 | 4.7445 |

| MPI scheduling | Median total (ms) | Calibration (ms) | LBE |
|---|---|---|---|
| guided | 5.3400 | 0.0000 | 0.9847 |
| dynamic | 6.6850 | 0.0000 | 0.9747 |
| static | 4.1528 | 0.0000 | 0.8509 |
| weighted | 4.5412 | 4.2915 | 0.8574 |
| hardware | 4.8691 | 0.0000 | 0.8554 |

![兩層 Scheduling](../results/mpi/figures/single-node-20261208-tile8/21_hierarchical_scheduling.png)

## 測量界線與限制

- request time 是 barrier 後到 input generation／distribution、simulation、gather／reorder／tail mask 完成的最大 rank elapsed time；不含 MPI_Init、parse、初始化 broadcast、oracle、calibration、warmups 與輸出檔案。setup 與 launcher wall time 另記。
- 每個階段各自取 max 僅供診斷，不能直接相加當作 global wall time。nonblocking 只比較 collective API，立即 Wait，沒有 overlap 實測。
- 原始 telemetry schema 1 的 active_compute_workers 欄位代表配置的 compute slots。原始 CSV／JSONL 保留不改；summary 另從每個 thread 的 tiles 計算 actual_busy_threads_median，並列 configured_compute_workers。後續 schema 2 已區分實際有工作的 threads。
- memory／communication buffer recycling 的開關同時影響 thread-local 與 communication buffers；本次沒有把這兩部分 allocation 收益完全拆開。
- Ablation 的參考配置固定為 4×2，並非所有候選中最佳 Hybrid。Without-pthread／without-MPI 會改變 compute 資源或程序模型，圖中明列 worker counts；without-tiling 也會減少可平行 tiles，不能全歸因於 cache。
- 程式只支援 normalized combinational binary AIGER，目前 backend 為 x86_64；不同 ARM／x86 架構的共同 executable 尚未提供。
- WSL、主機背景工作、CPU 頻率與虛擬化噪音仍存在；保留 mean／median／stdev／IQR。不同實驗組中相同設定的差異也顯示噪音，沒有宣稱小幅收益具有統計顯著性。

## 檔案與重現

- 初始 sweep：123 組／1,230 repeats：[raw timing](../results/mpi/raw/single-node-20261208-v1/timing.csv)、[summary](../results/mpi/summary/single-node-20261208-v1/mpi_summary.csv)、[manifest](../results/mpi/logs/single-node-20261208-v1/manifest.json)、[圖表](../results/mpi/figures/single-node-20261208-v1/figure_index.csv)。
- tile=8 follow-up：82 組／820 repeats：[raw timing](../results/mpi/raw/single-node-20261208-tile8/timing.csv)、[summary](../results/mpi/summary/single-node-20261208-tile8/mpi_summary.csv)、[manifest](../results/mpi/logs/single-node-20261208-tile8/manifest.json)、[圖表](../results/mpi/figures/single-node-20261208-tile8/figure_index.csv)。

程式與單機／多節點腳本見 [MPI_REPRODUCIBILITY.md](MPI_REPRODUCIBILITY.md)。每批 source_snapshot 與 manifest SHA256 相符，保留量測當時的程式；後續 telemetry／參數驗證修正不會回寫原始數據。

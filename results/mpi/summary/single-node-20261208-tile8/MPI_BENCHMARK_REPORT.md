# 單節點 MPI Benchmark Report — single-node-20261208-tile8

所有數值均來自實際執行。時間單位為 ms，記憶體為 MiB。每個設定預設 3 warmups、10 measured repeats；以下採 median，完整 samples／離散程度見 CSV。

執行環境為單台 WSL、i5-13500H。固定資源組使用相同 8 個 logical CPUs，選擇每個 WSL 暴露 virtual core 的一個 logical CPU；不能解讀為實體 P／E cores 或多節點結果。

## 固定資源實測

| Circuit | Configuration | Total median (ms) | Compute max-rank median (ms) | Critical-rank MPI API ratio | Max rank RSS (MiB) | Sum rank peak RSS (MiB) |
|---|---|---|---|---|---|---|
| adder | cpu-single 1×1 | 1.2536 | 0.6428 | 0.0000 | 23.1406 | 23.1406 |
| adder | mpi 1×1 | 1.6104 | 0.6493 | 0.1583 | 30.5508 | 30.5508 |
| adder | hybrid 1×8 | 1.8353 | 0.5013 | 0.2015 | 30.8086 | 30.8086 |
| adder | hybrid 2×4 | 1.4416 | 0.3852 | 0.2677 | 29.1680 | 51.3203 |
| adder | hybrid 4×2 | 1.9530 | 0.2961 | 0.2770 | 28.8281 | 91.6133 |
| adder | mpi 8×1 | 2.1492 | 0.1903 | 0.3679 | 28.5117 | 174.7422 |
| adder | pthread 1×8 | 1.0503 | 0.4007 | 0.0000 | 23.1406 | 23.1406 |
| bar | cpu-single 1×1 | 1.7898 | 1.4279 | 0.0000 | 23.1406 | 23.1406 |
| bar | mpi 1×1 | 1.9383 | 1.4260 | 0.0835 | 27.8867 | 27.8867 |
| bar | hybrid 1×8 | 1.1314 | 0.5994 | 0.1519 | 28.8086 | 28.8086 |
| bar | hybrid 2×4 | 1.8076 | 0.6672 | 0.2776 | 27.5000 | 49.5391 |
| bar | hybrid 4×2 | 1.4693 | 0.5725 | 0.3159 | 26.6328 | 89.7930 |
| bar | mpi 8×1 | 1.6142 | 0.4335 | 0.3051 | 26.6875 | 173.0391 |
| bar | pthread 1×8 | 1.0527 | 0.6036 | 0.0000 | 22.8906 | 22.8906 |
| multiplier | cpu-single 1×1 | 10.5457 | 10.1750 | 0.0000 | 23.3789 | 23.3789 |
| multiplier | mpi 1×1 | 10.4470 | 9.9354 | 0.0149 | 29.6758 | 29.6758 |
| multiplier | hybrid 1×8 | 3.7624 | 3.0808 | 0.0619 | 41.0586 | 41.0586 |
| multiplier | hybrid 2×4 | 3.9718 | 3.1967 | 0.0904 | 33.5586 | 61.5586 |
| multiplier | hybrid 4×2 | 4.4919 | 3.5893 | 0.1042 | 29.6719 | 103.1406 |
| multiplier | mpi 8×1 | 6.0420 | 4.8053 | 0.1931 | 28.4883 | 186.8906 |
| multiplier | pthread 1×8 | 3.3356 | 3.0073 | 0.0000 | 23.0469 | 23.0469 |

## 以相同資源回答比較問題

- **adder**：pthread 1×8 = 1.0503 ms；MPI 8×1 = 2.1492 ms；最佳 Hybrid 2×4 = 1.4416 ms。pthread/MPI 時間比 = 0.489；MPI/Hybrid 時間比 = 1.491。該組最低 median 為 pthread 1×8。
- **bar**：pthread 1×8 = 1.0527 ms；MPI 8×1 = 1.6142 ms；最佳 Hybrid 1×8 = 1.1314 ms。pthread/MPI 時間比 = 0.652；MPI/Hybrid 時間比 = 1.427。該組最低 median 為 pthread 1×8。
- **multiplier**：pthread 1×8 = 3.3356 ms；MPI 8×1 = 6.0420 ms；最佳 Hybrid 1×8 = 3.7624 ms。pthread/MPI 時間比 = 0.552；MPI/Hybrid 時間比 = 1.606。該組最低 median 為 pthread 1×8。

比值 >1 表示分母版本較快；這是本機本批資料的觀察，不是跨機器保證。最佳設定是在有限候選設定中挑選，未宣稱統計顯著或普遍最優。

## 時間與正確性定義

- `total_ms`：barrier 後開始，到該次輸入生成／分配、計算、收集與尾端遮罩完成；使用所有 ranks 的最大完整 elapsed time。包含各輪必要配置，不含 MPI_Init、parse、初始化 broadcast、校正、scalar oracle、warmup 與結果寫檔。
- setup 各項獨立記錄；launcher_wall_s 是整個 invocation（含啟動、oracle 與所有 repeats）的外部時間，存在 manifest，不能除以 repeats 當作 request latency。
- 獨立 scalar oracle 對所有 words／outputs 做完整比對；各 measured repeat 都比對。固定 seed 與 global word identity 使不同 rank counts、layout、distributed generation 的輸入完全相同。
- communication_ratio 是最慢 elapsed rank 的 MPI API time（含 wait／idle），不是純網路傳輸時間；dynamic master 的等待可能包含 workers 計算。不能把各階段各自的 max 相加當作 wall time。
- nonblocking 版本使用 Iscatterv／Igatherv 後立即 Wait，只比較 API 寫法；沒有實作 double-buffer overlap，也沒有宣稱重疊成功。

## 記憶體與工作分配

- Peak RSS 是每個 process 從啟動起的 high-water mark，包含 scalar oracle／校正／warmup；sum_rank_peak_rss 不是同時 peak，且 shared pages 可能重複計算。另有同步後採樣的 current RSS／PSS sum 與顯式配置 bytes。
- buffer recycling 關閉時釋放 thread-local vector，OS allocator 不一定立即歸還 RSS；不能單靠 RSS 推論 allocation 次數。
- dynamic／guided 使用 dedicated rank 0；4×2 實際只有 6 compute workers，8×1 只有 7。master 仍占保留資源；因此不能將它們和 static 8 workers 的差異全部歸因於 scheduler。
- weighted 使用不同 seed 的獨立 calibration data，先 warmup 再測 5 次；calibration_ms 另記，並未用測試最佳時間當權重。hardware 權重在本機同型配置固定為 1,1,1,1，這是明示的 equal-capacity 假設。
- 所有 rank 的 hostname、CPU model、CPU affinity 與 thread stats 均保留於 raw CSV／JSONL。

## Scheduling、GROUPS 與 Communication 結果

| Configuration | Median total (ms) | LBE | Calibration (ms) |
|---|---|---|---|
| hierarchical_scheduling: hardware/static G4 rank-major centralized blocking | 4.2025 | 0.8511 | 0.0000 |
| hierarchical_scheduling: guided/dynamic G4 rank-major centralized blocking | 5.3400 | 0.9847 | 0.0000 |
| hierarchical_scheduling: weighted/static G4 rank-major centralized blocking | 4.5979 | 0.8619 | 4.5122 |
| hierarchical_scheduling: dynamic/dynamic G4 rank-major centralized blocking | 6.6850 | 0.9747 | 0.0000 |
| hierarchical_scheduling: static/dynamic G4 rank-major centralized blocking | 4.1528 | 0.8509 | 0.0000 |
| hierarchical_scheduling: static/static G4 rank-major centralized blocking | 5.1800 | 0.9322 | 0.0000 |
| hierarchical_scheduling: weighted/dynamic G4 rank-major centralized blocking | 4.5412 | 0.8574 | 4.2915 |
| groups: static/dynamic G8 rank-major centralized blocking | 4.7445 | 0.9006 | 0.0000 |
| groups: static/dynamic G1 rank-major centralized blocking | 4.2964 | 0.8933 | 0.0000 |
| hierarchical_scheduling: dynamic/static G4 rank-major centralized blocking | 5.3982 | 0.9799 | 0.0000 |
| groups: static/dynamic G4 rank-major centralized blocking | 4.1277 | 0.8485 | 0.0000 |
| hierarchical_scheduling: hardware/dynamic G4 rank-major centralized blocking | 4.8691 | 0.8554 | 0.0000 |
| groups: static/dynamic G2 rank-major centralized blocking | 5.6662 | 0.9109 | 0.0000 |
| hierarchical_scheduling: guided/static G4 rank-major centralized blocking | 5.3941 | 0.9886 | 0.0000 |

Calibration 成本需依實際重用次數攤提；本表的 request time 不包含它。Distributed generation 只適用於可重建 random inputs，不能當成一般外部輸入傳送的等價替代。

## 尚未執行／不適用

- 真正多節點 Strong／Weak Scaling、big／little／mixed、跨網路 transport、SLURM plugin／binding 相容性：本機沒有叢集 allocation。
- 多 NUMA domain／remote memory：本機只有一個 domain。
- MPI derived datatype、double buffering、computing master、throughput-aware adaptive chunk：本次未實作／未測；guided chunk 已實作。
- MPI + OpenMP：原專案沒有獨立 OpenMP simulator，本次採 pthread。
- 真實 NIC traffic 與硬體 cache counters：沒有量測來源；logical payload 不能解讀為實際 network traffic。

多節點可用 scripts/mpi_scalability.sbatch 與 scripts/mpi_multi_node.sh，必須先在目標叢集編譯及確認 partition／MPI plugin。

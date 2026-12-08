# 單節點 MPI Benchmark Report — single-node-20261208-v1

所有數值均來自實際執行。時間單位為 ms，記憶體為 MiB。每個設定預設 3 warmups、10 measured repeats；以下採 median，完整 samples／離散程度見 CSV。

執行環境為單台 WSL、i5-13500H。固定資源組使用相同 8 個 logical CPUs，選擇每個 WSL 暴露 virtual core 的一個 logical CPU；不能解讀為實體 P／E cores 或多節點結果。

## 固定資源實測

| Circuit | Configuration | Total median (ms) | Compute max-rank median (ms) | Critical-rank MPI API ratio | Max rank RSS (MiB) | Sum rank peak RSS (MiB) |
|---|---|---|---|---|---|---|
| adder | cpu-single 1×1 | 1.5374 | 0.6673 | 0.0000 | 23.5977 | 23.5977 |
| adder | mpi 1×1 | 1.4850 | 0.4813 | 0.1939 | 31.0625 | 31.0625 |
| adder | hybrid 1×8 | 1.5591 | 0.5236 | 0.1815 | 35.6211 | 35.6211 |
| adder | hybrid 2×4 | 1.4931 | 0.4768 | 0.2733 | 31.6055 | 55.9648 |
| adder | hybrid 4×2 | 1.6904 | 0.5274 | 0.3064 | 29.5312 | 96.2891 |
| adder | mpi 8×1 | 2.1034 | 0.2315 | 0.3418 | 29.0625 | 178.7031 |
| adder | pthread 1×8 | 1.1108 | 0.4951 | 0.0000 | 23.4375 | 23.4375 |
| bar | cpu-single 1×1 | 1.4184 | 1.0840 | 0.0000 | 23.4375 | 23.4375 |
| bar | mpi 1×1 | 1.7081 | 1.1360 | 0.1049 | 29.3750 | 29.3750 |
| bar | hybrid 1×8 | 2.1485 | 1.4300 | 0.1260 | 41.7773 | 41.7773 |
| bar | hybrid 2×4 | 1.9553 | 1.2339 | 0.1577 | 33.6602 | 61.8906 |
| bar | hybrid 4×2 | 2.1597 | 1.1108 | 0.1968 | 29.6094 | 102.1992 |
| bar | mpi 8×1 | 2.5920 | 1.3801 | 0.2903 | 28.4062 | 185.2656 |
| bar | pthread 1×8 | 1.7673 | 1.2967 | 0.0000 | 23.5703 | 23.5703 |
| multiplier | cpu-single 1×1 | 17.9035 | 17.4245 | 0.0000 | 24.0586 | 24.0586 |
| multiplier | mpi 1×1 | 15.4444 | 14.8387 | 0.0149 | 41.4297 | 41.4297 |
| multiplier | hybrid 1×8 | 22.9565 | 22.1574 | 0.0135 | 134.2852 | 134.2852 |
| multiplier | hybrid 2×4 | 20.9401 | 20.2870 | 0.0187 | 80.0625 | 154.5156 |
| multiplier | hybrid 4×2 | 22.6952 | 21.6650 | 0.0245 | 52.8281 | 196.1602 |
| multiplier | mpi 8×1 | 22.7732 | 21.3619 | 0.1146 | 40.2969 | 280.8086 |
| multiplier | pthread 1×8 | 21.9833 | 21.5363 | 0.0000 | 116.1602 | 116.1602 |

## 以相同資源回答比較問題

- **adder**：pthread 1×8 = 1.1108 ms；MPI 8×1 = 2.1034 ms；最佳 Hybrid 2×4 = 1.4931 ms。pthread/MPI 時間比 = 0.528；MPI/Hybrid 時間比 = 1.409。該組最低 median 為 pthread 1×8。
- **bar**：pthread 1×8 = 1.7673 ms；MPI 8×1 = 2.5920 ms；最佳 Hybrid 2×4 = 1.9553 ms。pthread/MPI 時間比 = 0.682；MPI/Hybrid 時間比 = 1.326。該組最低 median 為 pthread 1×8。
- **multiplier**：pthread 1×8 = 21.9833 ms；MPI 8×1 = 22.7732 ms；最佳 Hybrid 2×4 = 20.9401 ms。pthread/MPI 時間比 = 0.965；MPI/Hybrid 時間比 = 1.088。該組最低 median 為 hybrid 2×4。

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
| communication: static/dynamic G4 rank-major centralized nonblocking | 22.4734 | 0.9650 | 0.0000 |
| hierarchical_scheduling: weighted/static G4 rank-major centralized blocking | 24.0877 | 0.9734 | 153.7941 |
| communication: static/dynamic G4 per-pi centralized nonblocking | 23.3321 | 0.9715 | 0.0000 |
| hierarchical_scheduling: guided/dynamic G4 rank-major centralized blocking | 22.3541 | 0.9641 | 0.0000 |
| hierarchical_scheduling: weighted/dynamic G4 rank-major centralized blocking | 21.4580 | 0.9691 | 155.6876 |
| communication: static/dynamic G4 rank-major centralized blocking | 22.4741 | 0.9503 | 0.0000 |
| communication: static/dynamic G4 per-pi centralized blocking | 23.2574 | 0.9769 | 0.0000 |
| hierarchical_scheduling: dynamic/dynamic G4 rank-major centralized blocking | 21.1619 | 0.8900 | 0.0000 |
| hierarchical_scheduling: static/dynamic G4 rank-major centralized blocking | 20.9219 | 0.9748 | 0.0000 |
| groups: static/dynamic G2 rank-major centralized blocking | 23.9342 | 0.9707 | 0.0000 |
| hierarchical_scheduling: hardware/dynamic G4 rank-major centralized blocking | 23.5844 | 0.9754 | 0.0000 |
| communication: static/dynamic G4 rank-major distributed blocking | 21.7835 | 0.9672 | 0.0000 |
| groups: static/dynamic G4 rank-major centralized blocking | 23.8812 | 0.9644 | 0.0000 |
| groups: static/dynamic G8 rank-major centralized blocking | 21.8727 | 0.9744 | 0.0000 |
| hierarchical_scheduling: hardware/static G4 rank-major centralized blocking | 23.6948 | 0.9776 | 0.0000 |
| groups: static/dynamic G1 rank-major centralized blocking | 22.1284 | 0.9618 | 0.0000 |
| hierarchical_scheduling: guided/static G4 rank-major centralized blocking | 22.7397 | 0.9689 | 0.0000 |
| hierarchical_scheduling: dynamic/static G4 rank-major centralized blocking | 22.1380 | 0.8924 | 0.0000 |
| hierarchical_scheduling: static/static G4 rank-major centralized blocking | 22.8247 | 0.9609 | 0.0000 |

Calibration 成本需依實際重用次數攤提；本表的 request time 不包含它。Distributed generation 只適用於可重建 random inputs，不能當成一般外部輸入傳送的等價替代。

## 尚未執行／不適用

- 真正多節點 Strong／Weak Scaling、big／little／mixed、跨網路 transport、SLURM plugin／binding 相容性：本機沒有叢集 allocation。
- 多 NUMA domain／remote memory：本機只有一個 domain。
- MPI derived datatype、double buffering、computing master、throughput-aware adaptive chunk：本次未實作／未測；guided chunk 已實作。
- MPI + OpenMP：原專案沒有獨立 OpenMP simulator，本次採 pthread。
- 真實 NIC traffic 與硬體 cache counters：沒有量測來源；logical payload 不能解讀為實際 network traffic。

多節點可用 scripts/mpi_scalability.sbatch 與 scripts/mpi_multi_node.sh，必須先在目標叢集編譯及確認 partition／MPI plugin。

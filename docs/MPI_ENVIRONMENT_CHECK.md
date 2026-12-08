# MPI 實驗環境檢查

檢查日期：2026-12-08（Asia/Taipei）。本文件僅記錄環境與 smoke test，尚未產生 AIG 效能 benchmark 結論。

## 結論

目前環境足以進行單機 MPI、pthread、Hybrid、Scheduling 與 Communication 的程式開發及受控測試，**不足以完成 experiment_prompt_v1.txt 的所有實驗**。

多節點 Strong Scaling 與 big／little／mixed 需要可登入、已分配資源的真實叢集；NUMA remote-memory 實驗在目前單一 NUMA domain 不適用。不可將同一台機器上的多個 MPI processes 當作多節點數據。

## 已確認的環境

| 項目 | 實際狀態 |
|---|---|
| 主機 | VICTUS；Windows 11 + WSL Ubuntu 26.04.1 |
| CPU | Intel Core i5-13500H；WSL 暴露 16 logical CPUs |
| 虛擬拓樸 | WSL 顯示 8 cores × 2 threads；不能據此推定實體 P／E core 分布 |
| SIMD | CPU flags 含 AVX2；probe 亦實際執行 AVX2 AND-NOT 並比對 scalar |
| NUMA | 1 domain；local CPU affinity 0–15 |
| WSL RAM | 約 7.6 GiB，檢查時約 6.6 GiB available；Swap 2 GiB |
| 主機 RAM | 約 16 GiB，第一次檢查時可用約 1 GiB；屬瞬時值 |
| 專案磁碟 | C 槽使用率約 99%，剩約 7.8 GiB；大型結果與 builds 必須先估算 |
| WSL root 磁碟 | 顯示大量邏輯剩餘空間，但虛擬磁碟的實際成長仍受 Windows 儲存空間限制 |
| Compiler | gcc／g++／make 可用 |
| MPI | Open MPI 5.0.10；mpicxx 編譯及 1／2／4 ranks 執行通過 |
| Threads | pthread 編譯、啟動、join 通過；MPI_THREAD_FUNNELED 支援通過 |
| 繪圖 | Python、NumPy、Matplotlib；實際產生 PNG（200 DPI）及 SVG |
| 記憶體介面 | getrusage、/proc/self/status、/proc/self/smaps_rollup 可讀 |
| EPFL | 已取得官方 lsils/benchmarks checkout；commit 記錄於 preflight |
| SLURM | 無 srun／sbatch／sinfo／sacct；無 SLURM_JOB_ID 或 allocation |
| perf | 程式存在，但 WSL 未暴露 cycles／instructions 硬體事件 |

MPI launcher 的 `mpirun --version` 有缺少 help-schizo-ompi.txt 的套件訊息資源問題。使用 `ompi_info --version` 與 `mpicxx --showme:version` 確認版本；真正的 MPI collectives 與 pthread 測試通過。這項顯示問題未宣稱已修復。

## 已補齊工具

在 Ubuntu 安裝 openmpi-bin、libopenmpi-dev、python3-matplotlib、python3-numpy、nlohmann-json3-dev、cmake、numactl、libpmix-bin；openmpi-common 已存在。未在本機安裝 SLURM server，因為本機 scheduler 無法取代真實叢集。

## 實驗可行性

| 實驗 | 目前可行性 | 條件／限制 |
|---|---|---|
| M0 CPU baselines、M1 Static MPI | 可開發並實測 | 尚需建立獨立 benchmark backend |
| M2 metadata／buffer reuse、distributed input、layout | 可開發並實測 | 單機共享記憶體 transport 的結果不能外推至網路 |
| M3 MPI + pthread | 可開發並實測 | 控制 CPU affinity，避免超出允許的 logical CPUs |
| M4 weighted scheduling | 可單機測試演算法與 calibration | 真正異質節點效益待叢集 |
| M5／M6 dynamic 與 hierarchical scheduling | 可開發並實測 | 必須分列 dedicated master 與 compute workers |
| M7 non-blocking／double buffering | 可開發並實測 | 是否 overlap 需實測，不能從 API 名稱推論 |
| M8 NUMA | 部分不適用 | 僅一個 NUMA domain，不能量測 remote NUMA 效果 |
| MPI-A 固定單機資源比較 | 可執行 | 以允許的 CPUs 為上限；記錄 WSL 虛擬化限制 |
| MPI-B 多節點 Strong Scaling | 無法執行 | 缺第二台以上節點與可使用的叢集 |
| MPI-C Weak Scaling | 可做單機 rank scaling | 多節點結果另列 Pending |
| MPI-D／E pattern 與 circuit sensitivity | 有條件可執行 | 大電路需 tiling、recycling、記憶體預估 |
| MPI-F big／little／mixed | 無法執行 | 缺真實異質節點、allocation、硬體資訊 |
| MPI-G–K 單機調參、記憶體、ablation | 可開發並實測 | OpenMP backend 尚未存在；不能將 pthread 範例當成完成版 |
| srun MPI plugin／binding 相容性 | 尚不能確認 | 必須在實際叢集檢查 `srun --mpi=list` 等設定 |
| cache misses／硬體 bandwidth profiling | 受限 | perf 硬體事件不可用；時間、RSS 與顯式 bytes 仍可量測 |

## Repository 前置缺口

目前 checkout 是 ABC，已有 bit-parallel 模擬參考與 MiniAIG parser，但沒有任務文件假定的獨立 CPU SIMD／GROUPS benchmark、pattern tiling backend、pthread pool、動態工作佇列、既有 CSV 與 optimization docs。`src/runabc.c -t` 是多個獨立 ABC synthesis sessions 的一致性測試，並非 pattern-level simulation parallelization。

這些是待實作軟體，不是再安裝某個套件即可解決。不能以 README 範例通過作為 MPI 模擬器已完成的證據。

## 記憶體與儲存注意事項

單一完整 intermediate array 約需 `node_count * ceil(pattern_count / 64) * 8` bytes。若每個 thread 複製完整陣列，還需乘上 thread 數；加上 MPI circuit 複本、input、output、communication buffers 與 runtime RSS 才是總預估。後續優先使用 pattern tiling，並在啟動大型設定前估算 aggregate memory。

正式量測前建議關閉高記憶體／CPU 背景工作，並釋出更多 C 槽空間。WSL 的 `available` 與 Windows 的 free RAM 是不同視角，不可相加，也不能單看其中之一保證不會 OOM。

## 重現檢查

在 WSL 的專案根目錄執行：

```bash
python3 benchmarks/check_mpi_environment.py
```

每次寫入新的 `results/mpi/preflight/<UTC timestamp>/`，不覆蓋舊記錄。內含工具版本、CPU／NUMA、記憶體、磁碟、套件問題、MPI rank／affinity／RSS、PNG／SVG probe 與 environment.json。

MPI probe 對 65 patterns 計算 `a & ~b`，與逐 bit scalar oracle 全部比對；4 ranks 包含兩個零工作 rank。這只驗證執行環境，不是完整 AIG simulator correctness 或效能實驗。

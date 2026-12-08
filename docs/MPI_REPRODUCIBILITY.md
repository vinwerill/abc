# MPI Reproducibility Guide

## 環境與依賴

Linux／WSL，C++17 compiler、pthread、MPI C++ wrapper（實際使用 MPI C API）、nlohmann JSON headers，以及 Python 3／NumPy／Matplotlib。Ubuntu 可安裝：

目前 backend 以 x86_64／GCC-compatible compiler 為目標；packed 是不要求 AVX2 的 x86 baseline，不代表同一 executable 可跨 ARM／x86 執行。叢集可用 CXX／MPICXX 指定 compiler wrapper，JSON_INCLUDE 指向含 nlohmann/ 的 include 目錄。

```bash
sudo apt-get update
sudo apt-get install build-essential openmpi-bin libopenmpi-dev nlohmann-json3-dev python3-numpy python3-matplotlib numactl
```

在叢集上優先使用管理員提供的 compiler／MPI modules，所有節點需相容的 executable／MPI libraries。不要把 WSL binary 直接視為叢集可用 binary；請在目標環境重新編譯。

EPFL checkout：

```bash
git clone --depth 1 https://github.com/lsils/benchmarks.git benchmarks/epfl
git -C benchmarks/epfl rev-parse HEAD
```

本次 EPFL commit 為 `82d8cc6910419298e713a46644ed59fd3df53038`；ABC commit 為 `4669be7aff551411bb05fe724389300818625205`。新增實驗程式未 commit；每批 manifest 保存 source SHA256。

## 建置與驗證

在 repository root 執行：

```bash
bash scripts/build_mpi.sh
bash scripts/validate_mpi.sh
python3 benchmarks/check_mpi_environment.py
python3 benchmarks/test_mpi.py --out "results/mpi/correctness/$(date -u +%Y%m%dT%H%M%SZ)"
```

產物：`build/mpi/benchmark_cpu`（不連結 MPI）、`build/mpi/benchmark_mpi`。建置不改原本 ABC Makefile，也不需重新建置 libabc.a。

## CLI 範例

```bash
mpirun --bind-to none --nooversubscribe -np 4 ./build/mpi/benchmark_mpi \
  --circuit benchmarks/epfl/arithmetic/multiplier.aig \
  --patterns 65536 --threads 2 --simd avx2 --groups 4 --tile-words 8 \
  --mpi-schedule static --mpi-chunk 4 --thread-schedule dynamic --thread-chunk 1 \
  --communication blocking --layout rank-major --input-distribution centralized \
  --buffer-recycling 1 --metadata-reuse 1 --warmup 3 --repeat 10 --seed 42 --verify \
  --csv results/mpi/manual/timing.csv --json results/mpi/manual/samples.jsonl
```

`--mpi-schedule`：static／hardware／weighted／dynamic／guided。Hardware 另需 `--weights 1,1,1,1` 等明示權重（每 rank 一個）；weighted 自行做獨立 calibration。Dynamic／guided 需要至少兩個 ranks，rank 0 是 dedicated master。

`--simd`：scalar／packed／avx2；AVX2 先做 runtime ISA 檢查，異質 cluster 未確認共同 ISA 時請使用 packed。GROUPS：1／2／4／8。Layout：rank-major／per-pi；communication：blocking／nonblocking（後者立即 Wait，沒有 overlap）。Input distribution：centralized／distributed（後者只有可重建 random input 語意）。

`--verify` 對全部輸出與 scalar oracle 比對；oracle／校正／warmup 都在 request timing 外。不要把沒有 `--verify` 的結果與本次驗證過的 peak RSS 視為相同記憶體條件。

目前 dynamic／guided 僅支援 blocking rank-major task payload；不支援的 communication／layout 組合會拒絕執行。程式會在配置大型 buffers 前檢查每 rank 的保守 1,200 MiB cap，以及每個 shared-memory node aggregate estimate 不超過當下 MemAvailable 的 65%。這是保守的 Linux 視角預估，不能保證主機背景工作或 WSL 主機記憶體壓力永遠不變。

## 單節點完整實驗

```bash
bash scripts/mpi_single_node.sh
```

此 suite 需要至少 8 個可用 logical CPUs，會選擇每個 WSL 暴露 core 的一個 CPU，記錄 cpuset 並檢查各 ranks 不重疊。不足八個 CPUs 時請使用 CLI 自訂較小配置。

只重現特定組別與 tile：

```bash
python3 benchmarks/run_mpi_benchmark.py --run-id my-new-run --tile-words 8 \
  --experiment fixed_resources,strong_scaling_single_node,pattern_crossover
python3 benchmarks/collect_mpi_results.py --run-id my-new-run
python3 benchmarks/plot_mpi_results.py --run-id my-new-run
```

run-id 需全新，避免覆蓋完成的 raw results。各批保存 raw CSV、每次 invocation 的 JSONL、command／launcher_wall、hardware、source SHA256、以及逐設定 Markdown log。亂數 seed=42、預設 warmup=3／repeat=10。

## SLURM 多節點

先在實際叢集確認：

```bash
sinfo -o '%P %a %l %D %c %m %f'
srun --mpi=list
mpicxx --showme:version
```

確認你可用的 partition／account／nodes，以及 MPI plugin 與編譯器相容性。以下 `<partition>`／`<account>` 需替換成真實值，沒有假定 big／little／mixed 已存在。

從 repository root 提交（整個 checkout、binary、circuits、results 需位於所有節點可存取的共同路徑）：

```bash
bash scripts/build_mpi.sh
sbatch --partition=<partition> --account=<account> \
  --nodes=2 --ntasks-per-node=1 --cpus-per-task=4 \
  --export=ALL,SUITE=all,MPI_PLUGIN=pmix,SIMD=packed,TILE_WORDS=8 \
  scripts/mpi_scalability.sbatch
```

如果叢集不需要 account，省略 `--account`。將 pmix 換成 `srun --mpi=list` 所支援且與該 MPI runtime 相容的值；腳本會檢查列表，但實際 plugin ABI 相容性仍需在叢集 smoke run 確認。

在既有 allocation 裡也可執行：

```bash
bash scripts/run_mpi_strong_scaling.sh
bash scripts/run_mpi_weak_scaling.sh
bash scripts/run_mpi_dynamic.sh
bash scripts/run_mpi_weighted.sh
```

其他 wrappers：run_mpi_static／hybrid／memory／all.sh。每次 invocation 產生新批次；若要做 rank／thread grid，分別提交符合配置的 allocation，維持相同總 CPU 資源比較。修改 THREADS_PER_RANK／RANKS_PER_NODE 不得超過 allocation。

環境變數：CIRCUIT、PATTERNS、PATTERNS_PER_RANK、THREADS_PER_RANK、RANKS_PER_NODE、SIMD、GROUPS_COUNT、TILE_WORDS、MPI_CHUNK_SIZE、THREAD_CHUNK_SIZE、THREAD_SCHEDULE、INPUT_DISTRIBUTION、COMMUNICATION_LAYOUT、COMMUNICATION_METHOD、BUFFER_RECYCLING、METADATA_REUSE、WARMUP、REPEAT。

big／little／mixed：以實際 partition 名稱分別提交同一腳本，保持資源及 kernel 相同；腳本記錄每個節點 CPU model／ISA／hostname，不以 partition 名稱推定硬體。Hardware weights 需另外明示來源，calibration weighted 不需要預知測試 throughput。

所有 rank 的 telemetry 由 rank 0 統一寫入，避免 CSV 同時寫入。腳本記錄 SLURM_JOB_ID／NODELIST／allocation、MPI rank affinity 與 sacct；job 執行中取得的 accounting 可能未完成，job 結束後應再查詢一次。

## 沒有 SLURM 的多節點

需先確認 SSH、hostname resolution、MPI 版本、shared path、可用 slots 與使用資源授權：

```bash
HOSTFILE=/shared/hosts RANKS=4 THREADS_PER_RANK=2 SIMD=packed \
  bash scripts/mpi_hostfile.sh
```

Hostfile 的 slots 與 threads/rank 必須符合實際可用 CPUs。程式會在每台主機的 local communicator 分配不重疊 cpusets；仍需操作者提供正確的叢集 allocation／容器 cpuset，不能用未限制的 hostfile 取得他人 CPUs。

## 尚未在真實叢集驗證

本次只做 shell syntax 與「無 allocation 必須拒絕執行」測試。未在真實 SLURM／多節點執行；因此不能保證特定叢集的 module、PMIx plugin 或 filesystem 設定已可用。多節點數據與 heterogeneous plots 目前 Pending。

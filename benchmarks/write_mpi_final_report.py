"""Link the initial controlled sweep and the follow-up tile-size experiment."""
import argparse
import csv
from pathlib import Path
import statistics
from run_mpi_benchmark import ROOT
from collect_mpi_results import table

V1='single-node-20261208-v1'
V2='single-node-20261208-tile8'


def load(batch,filename='mpi_summary.csv'):
    with (ROOT/'results/mpi/summary'/batch/filename).open() as stream:
        rows=list(csv.DictReader(stream))
    for row in rows:
        for key in ('total_ms','compute_ms','scatter_ms','gather_ms','calibration_ms','communication_ratio',
                    'peak_rank_rss_mib','sum_rank_peak_rss_mib','load_balance_efficiency','scaling_speedup'):
            if row.get(key,'')!='':row[key]=float(row[key])
    return rows


def select(rows,**conditions):
    return [row for row in rows if all(str(row[key])==str(value) for key,value in conditions.items())]


def implementation_changes(batch):
    if batch == V1:
        return '''這批之前新增獨立 benchmark backend；不是修改 ABC 原有 `giaSimBase.c`。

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

'''
    return '''這批沒有重寫 CPU／MPI kernel。經 snapshot SHA256 比對，兩批的 `include/mpi/cpu_backend.hpp` 與 `src/mpi/mpi_main.cpp` 完全相同；在三個有保存 snapshot 的 benchmark 核心檔案中，實際 source 修改只在 `benchmarks/run_mpi_benchmark.py::main()`：

1. 新增 `--tile-words` 選項（預設仍是 64），讓未明示 tile 的設定可使用該次指定值。
2. `--experiment` 從單一名稱篩選改為逗號分隔的多組篩選。
3. defaults 的 `tile_words` 從固定 64 改讀 `args.tile_words`。
4. manifest 新增 `default_tile_words`，保存實際使用值。

這批以 `--tile-words 8` 執行 82 組設定；不是永久將 Config／CLI 預設改成 8。`without_tiling` 等有明示 tile override 的設定仍採自己的值。

```bash
python3 benchmarks/run_mpi_benchmark.py \\
  --run-id single-node-20261208-tile8 --tile-words 8 \\
  --experiment fixed_resources,strong_scaling_single_node,pattern_crossover,hierarchical_scheduling,groups,ablation
```

真實變更：[tile8_followup.patch](../results/mpi/changes/tile8_followup.patch)；作用與限制：[階段 B](MPI_IMPLEMENTATION_CHANGES.md#階段-b第二批-tile8-真正改了什麼)。縮小 tile 使用的是第一批就已存在的 `Pool::tile()`，減少 intermediate working set；不是新 SIMD algorithm。

'''


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--log-only',action='store_true',help='Update only the experiment log; preserve the final benchmark report')
    args=parser.parse_args()
    original=load(V1);tuned=load(V2)
    fixed=select(tuned,experiment='fixed_resources')
    comparisons=[]
    for circuit in sorted(set(row['circuit'] for row in fixed)):
        group=[row for row in fixed if row['circuit']==circuit and row['total_workers']=='8']
        cpu=next(row for row in group if row['implementation']=='pthread')
        mpi=next(row for row in group if row['implementation']=='mpi')
        multi=min([row for row in group if row['implementation']=='hybrid' and int(row['mpi_ranks'])>1],key=lambda r:r['total_ms'])
        wrapper=next(row for row in group if row['implementation']=='hybrid' and row['mpi_ranks']=='1')
        comparisons.append({'circuit':Path(circuit).stem,'pthread_ms':cpu['total_ms'],'mpi_ms':mpi['total_ms'],
                            'hybrid_config':f"{multi['mpi_ranks']}×{multi['threads_per_rank']}",'hybrid_ms':multi['total_ms'],
                            'wrapper_ms':wrapper['total_ms'],'mpi_api_percent':mpi['communication_ratio']*100,
                            'cpu_rss':cpu['sum_rank_peak_rss_mib'],'mpi_rss':mpi['sum_rank_peak_rss_mib'],
                            'hybrid_rss':multi['sum_rank_peak_rss_mib']})
    multiplier=next(row for row in comparisons if row['circuit']=='multiplier')
    tiling=sorted(select(original,experiment='memory_tiling'),key=lambda r:int(r['tile_words']))
    groups=sorted(select(tuned,experiment='groups'),key=lambda r:int(r['groups']))
    schedules=select(tuned,experiment='hierarchical_scheduling',thread_schedule='dynamic')
    stat=next(row for row in schedules if row['mpi_schedule']=='static')
    dyn=next(row for row in schedules if row['mpi_schedule']=='dynamic')
    weighted=next(row for row in schedules if row['mpi_schedule']=='weighted')
    text='# CPU／MPI 單節點實驗報告\n\n'
    text+=('已完成兩批共 **205 組設定、2,050 次 measured repeats**；每組 3 warmups、10 repeats，所有輸出完整比對 scalar，全部 PASS。'
           '另有 42 組 MPI 邊界設定各執行兩次、CPU-only 的獨立 Python oracle，以及 1,152 個 weighted partition 測試。\n\n'
           '環境：單台 WSL Ubuntu／Intel i5-13500H，固定使用 logical CPU IDs `0,2,4,6,8,10,12,14`。這是 WSL 暴露的 virtual topology，不能當作實體 P／E core mapping 或多節點結果。\n\n')
    text+='## 相同 8 個 logical CPUs 的結果\n\n'
    text+='65,536 patterns、AVX2、GROUPS=4、tile=8；採 median request time：\n\n'
    text+=table(comparisons,[('circuit','Circuit'),('pthread_ms','pthread 1×8 (ms)'),('mpi_ms','MPI 8×1 (ms)'),('hybrid_config','最佳多 rank Hybrid'),('hybrid_ms','Hybrid (ms)'),('mpi_api_percent','MPI 8×1 API time (%)')])
    text+='\n「多 rank Hybrid」限定 rank count >1；另測了 MPI runtime 包裝 pthread 的 1×8。單機 pthread 在以上三個 circuits 均較快。\n\n'
    text+=f'![固定資源執行時間](../results/mpi/figures/{V2}/01_execution_time.png)\n\n'
    text+='## 實驗問題的答案\n\n'
    text+=('1. **MPI 是否比 pthread 快？** 本批固定 8 CPUs、65,536 patterns、tile=8 的三個 circuits 都沒有；見上表。\n'
           f"2. **Hybrid 是否比 MPI-only 快？** multiplier 的多 rank Hybrid {multiplier['hybrid_config']} 是 {multiplier['hybrid_ms']:.4f} ms，"
           f"比 MPI 8×1 的 {multiplier['mpi_ms']:.4f} ms 快 {multiplier['mpi_ms']/multiplier['hybrid_ms']:.2f} 倍，但仍慢於 pthread {multiplier['pthread_ms']:.4f} ms。\n"
           '3. **最佳 rank count？** 不同 circuit／資源定義不同。固定 8 CPUs 的整體最佳都是 pthread-only；若限於真正多 rank Hybrid，候選如下表。純 MPI 的獨立 strong-scaling sweep 中，adder 最低 median 為 2 ranks、multiplier 為 8 ranks，不能直接外推成全域最優。\n'
           '4. **最佳 threads/rank？** 固定資源的整體最佳為不使用 MPI 的 8 pthreads；MPI 候選的 rank/thread 組合依 circuit 而異。\n'
           f"5. **Communication 比例？** 上表為最慢 elapsed rank 的 MPI API time，multiplier 8×1 約 {multiplier['mpi_api_percent']:.2f}%。包含 blocking wait／idle，並非純網路傳輸時間。\n"
           '6. **MPI 是否增加記憶體？** 增加 sum of rank process-lifetime peak RSS；注意 shared pages 可能重複計算，這不是同時 job peak。\n'
           f"7. **Dynamic 是否有效？** multiplier 4×2、pthread dynamic 時，static {stat['total_ms']:.4f} ms、dynamic {dyn['total_ms']:.4f} ms。"
           f"LBE 從 {stat['load_balance_efficiency']:.3f} 變成 {dyn['load_balance_efficiency']:.3f}，但總時間反而較長；dedicated master 只留下 6 compute workers。\n"
           f"8. **Weighted 是否優於 Dynamic？** 相同 4×2／thread dynamic 下，weighted {weighted['total_ms']:.4f} ms 較 dynamic 快，"
           f"但仍慢於 static，且另有 {weighted['calibration_ms']:.4f} ms 的 calibration setup；不能只看 request time 忽略校正。\n"
           '9. **GROUPS 是否仍有收益？** 未得到可泛化的穩定收益；tile=8 時 GROUPS=4／8 的主要 unrolled group block 不會執行（需要至少 16／32 words），改走 fallback AVX2 loop。微小差異不能當成 group parallelism 已生效的證據。\n'
           '10. **哪些 circuit／pattern 適合 MPI？** 較大的 multiplier 在 tile=8 的 MPI rank scaling 有加速，但本機仍未超越 pthread-only；adder 的 64–1,048,576 patterns sweep 中 MPI 8×1 未勝過 single-thread。Hybrid 在最大 adder case 勝過 single-thread，仍慢於 pthread。尚未對 multiplier 做完整 pattern crossover，不能聲稱已找到通用門檻。\n'
           '11. **big／little／mixed 有何差異？** 未執行：無真實異質叢集與 allocation。\n'
           '12. **是否值得整合最終 CPU backend？** 保留為可選 distributed backend 與研究介面；目前單節點預設優先 pthread／適當 tile，小 workload 優先 single-thread。不能從本機結果宣稱 MPI 為預設最快。\n'
           '13. **哪些尚未執行？** 真正多節點／異質節點／SLURM 相容性／NUMA remote-memory／NIC counters；derived datatype、double-buffer overlap、computing master、throughput-aware dynamic chunk 未實作或未測。\n\n')
    text+='## 記憶體比較\n\n'
    text+=table(comparisons,[('circuit','Circuit'),('cpu_rss','pthread sum peak RSS (MiB)'),('mpi_rss','MPI 8×1 sum peak RSS (MiB)'),('hybrid_rss','多 rank Hybrid sum peak RSS (MiB)')])
    text+=('\nPeak RSS 包含 oracle、calibration 與 warmup；每 rank current RSS、PSS、buffer bytes 另存 raw/memory.csv。'
           '不能把 sum of per-rank lifetime peaks 當成同時 job-memory peak。\n\n')
    text+='## Tile-size 追查\n\n'
    text+='第一批固定 multiplier、4 ranks×2 threads，只改 tile words：\n\n'
    text+=table(tiling,[('tile_words','Tile words'),('total_ms','Median total (ms)'),('sum_rank_peak_rss_mib','Sum rank peak RSS (MiB)')])
    t8=next(row for row in tiling if row['tile_words']=='8');t64=next(row for row in tiling if row['tile_words']=='64')
    text+=f"\n同批 controlled sweep 中 tile=8 約快 {t64['total_ms']/t8['total_ms']:.2f} 倍。較小 intermediate working set 可能改善 cache locality；未取得 cache hardware counters，因此這是與資料相符的解釋，並非 cache-miss 的直接量測。第二批另開新資料目錄驗證 tile=8，未覆蓋第一批。\n\n"
    text+='## GROUPS 與 Scheduling\n\n'
    text+=table(groups,[('groups','GROUPS'),('tile_words','Tile words'),('total_ms','Median total (ms)')])
    text+='\n'+table(schedules,[('mpi_schedule','MPI scheduling'),('total_ms','Median total (ms)'),('calibration_ms','Calibration (ms)'),('load_balance_efficiency','LBE')])
    text+=f'\n![兩層 Scheduling](../results/mpi/figures/{V2}/21_hierarchical_scheduling.png)\n\n'
    text+=('## 測量界線與限制\n\n'
           '- request time 是 barrier 後到 input generation／distribution、simulation、gather／reorder／tail mask 完成的最大 rank elapsed time；不含 MPI_Init、parse、初始化 broadcast、oracle、calibration、warmups 與輸出檔案。setup 與 launcher wall time 另記。\n'
           '- 每個階段各自取 max 僅供診斷，不能直接相加當作 global wall time。nonblocking 只比較 collective API，立即 Wait，沒有 overlap 實測。\n'
           '- 原始 telemetry schema 1 的 active_compute_workers 欄位代表配置的 compute slots。原始 CSV／JSONL 保留不改；summary 另從每個 thread 的 tiles 計算 actual_busy_threads_median，並列 configured_compute_workers。後續 schema 2 已區分實際有工作的 threads。\n'
           '- memory／communication buffer recycling 的開關同時影響 thread-local 與 communication buffers；本次沒有把這兩部分 allocation 收益完全拆開。\n'
           '- Ablation 的參考配置固定為 4×2，並非所有候選中最佳 Hybrid。Without-pthread／without-MPI 會改變 compute 資源或程序模型，圖中明列 worker counts；without-tiling 也會減少可平行 tiles，不能全歸因於 cache。\n'
           '- 程式只支援 normalized combinational binary AIGER，目前 backend 為 x86_64；不同 ARM／x86 架構的共同 executable 尚未提供。\n'
           '- WSL、主機背景工作、CPU 頻率與虛擬化噪音仍存在；保留 mean／median／stdev／IQR。不同實驗組中相同設定的差異也顯示噪音，沒有宣稱小幅收益具有統計顯著性。\n\n')
    text+='## 檔案與重現\n\n'
    for batch,label in [(V1,'初始 sweep：123 組／1,230 repeats'),(V2,'tile=8 follow-up：82 組／820 repeats')]:
        text+=f'- {label}：[raw timing](../results/mpi/raw/{batch}/timing.csv)、[summary](../results/mpi/summary/{batch}/mpi_summary.csv)、[manifest](../results/mpi/logs/{batch}/manifest.json)、[圖表](../results/mpi/figures/{batch}/figure_index.csv)。\n'
    text+=('\n程式與單機／多節點腳本見 [MPI_REPRODUCIBILITY.md](MPI_REPRODUCIBILITY.md)。'
           '每批 source_snapshot 與 manifest SHA256 相符，保留量測當時的程式；後續 telemetry／參數驗證修正不會回寫原始數據。\n')
    if not args.log_only:
        (ROOT/'docs/MPI_BENCHMARK_REPORT.md').write_text(text,encoding='utf-8')
    log=('# MPI Experiment Log\n\n'
         '本紀錄區分「新增實作」、「既有實作的參數調整」與「量測後修正」。完整檔案／函式／程式碼紀錄見 '
         '[MPI_IMPLEMENTATION_CHANGES.md](MPI_IMPLEMENTATION_CHANGES.md)；實際 unified diffs 與檔案清單見 '
         '[changes](../results/mpi/changes/file_inventory.csv)。原始 CSV／JSONL 與量測時的 snapshots 保留不變。\n\n')
    for batch,title,rows,hypothesis,decision in [
        (V1,'MPI-LOCAL-01 初始受控 sweep',original,'MPI 分配可能提升 throughput；較多 ranks 可能增加 runtime／memory 成本。','Conditional：保留實作與慢結果；tile sweep 發現 working-set 問題，另做 follow-up。'),
        (V2,'MPI-LOCAL-02 tile=8 follow-up',tuned,'縮小 intermediate working set 後，重新比較固定資源，避免用不合適 tile 判斷 MPI。','Keep：保留 tile=8 單機候選；單節點優先 pthread，MPI 保留為多節點可選 backend。')]:
        log+=f'## {title}\n\n'
        log+='### Objective\n\n比較相同 logical CPU 資源下 single-thread／pthread／MPI／Hybrid 的 request latency 與記憶體。\n\n'
        log+='### Hypothesis\n\n'+hypothesis+'\n\n'
        log+='### Implementation Changes\n\n'+implementation_changes(batch)
        log+='### Hardware Configuration\n\nWSL、i5-13500H、同一組 8 logical CPUs；非多節點。\n\n'
        log+='### Controlled Variables\n\n同 circuit、seed=42、AVX2 kernel、固定 cpuset；每項 experiment 的 defaults／overrides 見 manifest；3 warmups／10 repeats。\n\n'
        log+='### Manipulated Variables\n\n分組改 ranks／threads、pattern count、scheduling、chunks、GROUPS、tile、layout、input generation 或 recycling；不將跨資源 ablation 當單因子效果。\n\n'
        log+='### Correctness Results\n\n全部 measured repeats 與完整 scalar output 一致。\n\n'
        sample=[row for row in rows if row['experiment']=='fixed_resources' and Path(row['circuit']).stem=='multiplier']
        for row in sample:row['configuration']=f"{row['implementation']} {row['mpi_ranks']}×{row['threads_per_rank']}"
        log+='### Execution Time\n\n'+table(sample,[('configuration','Version'),('compute_ms','Compute max (ms)'),('scatter_ms','Scatter max (ms)'),('gather_ms','Gather max (ms)'),('total_ms','Total (ms)')])
        log+='\n### Memory Usage\n\n'+table(sample,[('configuration','Version'),('peak_rank_rss_mib','Rank peak (MiB)'),('sum_rank_peak_rss_mib','Sum rank peaks (MiB)')])
        log+='\n### Workload Distribution\n\n每 rank 的 host、words、tiles、compute／wait，以及每 thread 的 CPU 與 tiles 已保存在 rank_stats.csv／thread_stats.csv；不是從平均 throughput 推算。\n\n'
        log+='### Analysis\n\n'+('初始 tile=64 的大 working set 限制 throughput；memory_tiling 的 tile=8 提供較低時間與 RSS，需追查。' if batch==V1 else 'tile=8 改善 multiplier；固定 8 CPUs 時 pthread 仍勝過 MPI。Dynamic 改善 LBE 但 master 與 communication 成本使總時間增加。')+'\n\n'
        log+='### Decision\n\n'+decision+'\n\n'
        log+='### Next Experiment\n\n'+('以新批次做 tile=8 fixed-resource follow-up。' if batch==V1 else '在實際叢集先做小型 MPI smoke，再以相同資源執行多節點 strong／weak scaling；異質 weighted 結論等待實測。')+'\n\n'
        log+=f'逐設定即時紀錄：[EXPERIMENT_LOG.md](../results/mpi/logs/{batch}/EXPERIMENT_LOG.md)。\n\n'
    log+='''## MPI-POST-01 量測結束後的修正（不是新的效能實驗）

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
'''
    (ROOT/'docs/MPI_EXPERIMENT_LOG.md').write_text(log,encoding='utf-8')
    print('Wrote experiment log.' if args.log_only else 'Wrote combined final report and experiment log.')


if __name__=='__main__':main()

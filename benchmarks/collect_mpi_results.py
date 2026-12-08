"""Collect append-only raw data and summarize actual measurements only."""
import argparse
import csv
import json
from pathlib import Path
import statistics
import sys

from run_mpi_benchmark import ROOT, ingest

METRICS = ['total_ms', 'compute_ms', 'scatter_ms', 'gather_ms', 'packing_ms',
           'input_generation_ms', 'output_reordering_ms', 'broadcast_ms', 'calibration_ms',
           'wait_ms', 'scheduling_ms', 'throughput', 'geps', 'communication_ratio',
           'load_balance_efficiency', 'load_imbalance', 'peak_rank_rss_mib',
           'sum_rank_peak_rss_mib', 'sampled_sum_current_rss_mib', 'sampled_sum_pss_mib',
           'explicit_allocated_bytes', 'dispatch_count', 'logical_payload_bytes',
           'initial_broadcast_ms', 'oracle_ms', 'mpi_initialization_ms']
CONFIG = ['config_id', 'experiment', 'circuit', 'implementation', 'gate_count', 'node_count',
          'pi_count', 'po_count', 'depth', 'max_level_width', 'pattern_count', 'mpi_ranks',
          'threads_per_rank', 'total_workers', 'active_compute_workers', 'node_count_allocated',
          'simd', 'groups', 'tile_words', 'mpi_schedule', 'mpi_chunk', 'thread_schedule',
          'thread_chunk', 'communication_method', 'input_distribution', 'layout',
          'buffer_recycling', 'metadata_reuse', 'warmup', 'seed']


def read(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def write(path, rows):
    if not rows:
        rows = [{'status': 'Pending', 'reason': 'No measurements for this experiment in this run'}]
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault(row['config_id'], []).append(row)
    results = []
    for config, samples in grouped.items():
        result = {key: samples[0][key] for key in CONFIG}
        result['samples'] = len(samples)
        result['correctness'] = 'PASS' if all(row['correctness']=='PASS' for row in samples) else 'FAIL'
        for metric in METRICS:
            values = [float(row[metric]) for row in samples]
            result[metric] = statistics.median(values)
            if metric == 'total_ms':
                result['total_mean_ms'] = statistics.mean(values)
                result['total_stdev_ms'] = statistics.stdev(values) if len(values)>1 else 0
                result['total_min_ms'] = min(values)
                result['total_max_ms'] = max(values)
                ordered = sorted(values)
                result['total_q25_ms'] = ordered[(len(values)-1)//4]
                result['total_q75_ms'] = ordered[3*(len(values)-1)//4]
        results.append(result)
    return results


def table(rows, columns):
    out = '| '+' | '.join(label for _, label in columns)+' |\n'
    out += '|'+ '|'.join('---' for _ in columns)+'|\n'
    for row in rows:
        values = []
        for key, _ in columns:
            value = row[key]
            if isinstance(value, float):
                value = f'{value:.4f}'
            values.append(str(value))
        out += '| '+' | '.join(values)+' |\n'
    return out


def report(run_id, summary, dest):
    cluster=any(row['experiment'].startswith('cluster_') for row in summary)
    fixed = [row for row in summary if row['experiment']=='fixed_resources']
    for row in fixed:
        row['circuit_name'] = Path(row['circuit']).stem
        row['config'] = f"{row['implementation']} {row['mpi_ranks']}×{row['threads_per_rank']}"
    columns = [('circuit_name','Circuit'), ('config','Configuration'), ('total_ms','Total median (ms)'),
               ('compute_ms','Compute max-rank median (ms)'), ('communication_ratio','Critical-rank MPI API ratio'),
               ('peak_rank_rss_mib','Max rank RSS (MiB)'), ('sum_rank_peak_rss_mib','Sum rank peak RSS (MiB)')]
    text = f'# {"叢集" if cluster else "單節點"} MPI Benchmark Report — {run_id}\n\n'
    text += ('所有數值均來自實際執行。時間單位為 ms，記憶體為 MiB。每個設定預設 3 warmups、10 measured repeats；以下採 median，完整 samples／離散程度見 CSV。\n\n'
             '執行環境為單台 WSL、i5-13500H。固定資源組使用相同 8 個 logical CPUs，選擇每個 WSL 暴露 virtual core 的一個 logical CPU；不能解讀為實體 P／E cores 或多節點結果。\n\n')
    if cluster:
        text=text[:text.index('執行環境為單台 WSL')]+('本批由實際叢集執行；hostname、CPU model、node count、affinity、SLURM allocation 與 repeats 以 raw CSV／JSONL 為準。不同硬體批次不可合併解讀。\n\n')
    text += '## 固定資源實測\n\n'
    if fixed:
        text += table(sorted(fixed, key=lambda row:(row['circuit_name'],int(row['total_workers']),row['config'])), columns)
    else:
        text += '本次沒有 fixed_resources 資料。\n'
    text += '\n## 以相同資源回答比較問題\n\n'
    for circuit in sorted(set(row['circuit'] for row in fixed)):
        group = [row for row in fixed if row['circuit']==circuit]
        eight = [row for row in group if int(row['total_workers'])==8]
        pthread = next((row for row in eight if row['implementation']=='pthread'), None)
        mpi = next((row for row in eight if row['implementation']=='mpi'), None)
        hybrids = [row for row in eight if row['implementation']=='hybrid']
        if not (pthread and mpi and hybrids):
            continue
        hybrid = min(hybrids, key=lambda row:row['total_ms'])
        best = min(eight, key=lambda row:row['total_ms'])
        text += (f"- **{Path(circuit).stem}**：pthread 1×8 = {pthread['total_ms']:.4f} ms；MPI 8×1 = {mpi['total_ms']:.4f} ms；"
                 f"最佳 Hybrid {hybrid['mpi_ranks']}×{hybrid['threads_per_rank']} = {hybrid['total_ms']:.4f} ms。"
                 f"pthread/MPI 時間比 = {pthread['total_ms']/mpi['total_ms']:.3f}；MPI/Hybrid 時間比 = {mpi['total_ms']/hybrid['total_ms']:.3f}。"
                 f"該組最低 median 為 {best['config']}。\n")
    text += ('\n比值 >1 表示分母版本較快；這是本機本批資料的觀察，不是跨機器保證。最佳設定是在有限候選設定中挑選，未宣稱統計顯著或普遍最優。\n\n'
             '## 時間與正確性定義\n\n'
             '- `total_ms`：barrier 後開始，到該次輸入生成／分配、計算、收集與尾端遮罩完成；使用所有 ranks 的最大完整 elapsed time。包含各輪必要配置，不含 MPI_Init、parse、初始化 broadcast、校正、scalar oracle、warmup 與結果寫檔。\n'
             '- setup 各項獨立記錄；launcher_wall_s 是整個 invocation（含啟動、oracle 與所有 repeats）的外部時間，存在 manifest，不能除以 repeats 當作 request latency。\n'
             '- 獨立 scalar oracle 對所有 words／outputs 做完整比對；各 measured repeat 都比對。固定 seed 與 global word identity 使不同 rank counts、layout、distributed generation 的輸入完全相同。\n'
             '- communication_ratio 是最慢 elapsed rank 的 MPI API time（含 wait／idle），不是純網路傳輸時間；dynamic master 的等待可能包含 workers 計算。不能把各階段各自的 max 相加當作 wall time。\n'
             '- nonblocking 版本使用 Iscatterv／Igatherv 後立即 Wait，只比較 API 寫法；沒有實作 double-buffer overlap，也沒有宣稱重疊成功。\n\n'
             '## 記憶體與工作分配\n\n'
             '- Peak RSS 是每個 process 從啟動起的 high-water mark，包含 scalar oracle／校正／warmup；sum_rank_peak_rss 不是同時 peak，且 shared pages 可能重複計算。另有同步後採樣的 current RSS／PSS sum 與顯式配置 bytes。\n'
             '- buffer recycling 關閉時釋放 thread-local vector，OS allocator 不一定立即歸還 RSS；不能單靠 RSS 推論 allocation 次數。\n'
             '- dynamic／guided 使用 dedicated rank 0；4×2 實際只有 6 compute workers，8×1 只有 7。master 仍占保留資源；因此不能將它們和 static 8 workers 的差異全部歸因於 scheduler。\n'
             '- weighted 使用不同 seed 的獨立 calibration data，先 warmup 再測 5 次；calibration_ms 另記，並未用測試最佳時間當權重。hardware 權重在本機同型配置固定為 1,1,1,1，這是明示的 equal-capacity 假設。\n'
             '- 所有 rank 的 hostname、CPU model、CPU affinity 與 thread stats 均保留於 raw CSV／JSONL。\n\n')
    text += '## Scheduling、GROUPS 與 Communication 結果\n\n'
    selected = [row for row in summary if row['experiment'] in ('hierarchical_scheduling','groups','communication')]
    for row in selected:
        row['label'] = f"{row['experiment']}: {row['mpi_schedule']}/{row['thread_schedule']} G{row['groups']} {row['layout']} {row['input_distribution']} {row['communication_method']}"
    if selected:
        text += table(selected, [('label','Configuration'),('total_ms','Median total (ms)'),('load_balance_efficiency','LBE'),('calibration_ms','Calibration (ms)')])
    text += ('\nCalibration 成本需依實際重用次數攤提；本表的 request time 不包含它。Distributed generation 只適用於可重建 random inputs，不能當成一般外部輸入傳送的等價替代。\n\n'
             '## 尚未執行／不適用\n\n'
             '- 真正多節點 Strong／Weak Scaling、big／little／mixed、跨網路 transport、SLURM plugin／binding 相容性：本機沒有叢集 allocation。\n'
             '- 多 NUMA domain／remote memory：本機只有一個 domain。\n'
             '- MPI derived datatype、double buffering、computing master、throughput-aware adaptive chunk：本次未實作／未測；guided chunk 已實作。\n'
             '- MPI + OpenMP：原專案沒有獨立 OpenMP simulator，本次採 pthread。\n'
             '- 真實 NIC traffic 與硬體 cache counters：沒有量測來源；logical payload 不能解讀為實際 network traffic。\n\n'
             '多節點可用 scripts/mpi_scalability.sbatch 與 scripts/mpi_multi_node.sh，必須先在目標叢集編譯及確認 partition／MPI plugin。\n')
    if cluster:
        text=text.replace('- 真正多節點 Strong／Weak Scaling、big／little／mixed、跨網路 transport、SLURM plugin／binding 相容性：本機沒有叢集 allocation。',
                          '- 本批實際執行的節點與 scaling 組合以 CSV 為準；big／little／mixed 與 transport intensity 未必有獨立對照實驗，不能僅由 hostname 或 partition 推論。')
    (dest/'MPI_BENCHMARK_REPORT.md').write_text(text, encoding='utf-8')
    docs = ROOT/'docs'
    (docs/'MPI_BENCHMARK_REPORT.md').write_text(text+f'\n原始資料：[timing.csv](../results/mpi/raw/{run_id}/timing.csv)；完整圖表：[figures](../results/mpi/figures/{run_id}/)。\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--import-logs', action='store_true')
    args = parser.parse_args()
    raw = ROOT/'results/mpi/raw'/args.run_id
    logs = ROOT/'results/mpi/logs'/args.run_id
    raw.mkdir(parents=True, exist_ok=True)
    if args.import_logs:
        known = set(row['run_id'] for row in read(raw/'timing.csv')) if (raw/'timing.csv').exists() else set()
        for i, path in enumerate(sorted(logs.glob('*.jsonl'))):
            records = [json.loads(line) for line in path.read_text().splitlines()]
            if not records or records[0]['run_id'] in known:
                continue
            experiment = 'cluster_'+('weak' if '-weak-' in records[0]['run_id'] else 'strong' if '-strong-' in records[0]['run_id'] else records[0]['mpi_schedule'])
            ingest(records, raw, experiment, f'{i:03d}')
    rows = read(raw/'timing.csv')
    results = summarize(rows)
    # v1 raw data recorded configured compute slots under active_compute_workers.
    # Preserve raw CSV/JSONL, derive actual busy threads from recorded tile counts.
    worker_rows = read(raw/'thread_stats.csv')
    busy = {}
    for worker in worker_rows:
        key = (worker['config_id'], worker['repeat_id'])
        busy[key] = busy.get(key, 0) + (int(worker['tiles']) > 0)
    for row in results:
        row['configured_compute_workers'] = ((int(row['mpi_ranks'])-1) if row['mpi_schedule'] in ('dynamic','guided') else int(row['mpi_ranks']))*int(row['threads_per_rank'])
        row['actual_busy_threads_median'] = statistics.median(value for (config, _), value in busy.items() if config==row['config_id'])
        row['active_compute_workers'] = row['actual_busy_threads_median']
    manifest = json.loads((logs/'manifest.json').read_text()) if (logs/'manifest.json').exists() else {}
    variants = {item['config_id']: item['job'].get('variant','') for item in manifest.get('completed',[])}
    for row in results:
        row['variant'] = variants.get(row['config_id'],'')
    fixed = [row for row in results if row['experiment']=='fixed_resources']
    for row in results:
        baseline = next((other for other in fixed if other['circuit']==row['circuit'] and
                         other['pattern_count']==row['pattern_count'] and other['implementation']=='cpu-single'), None)
        row['speedup_vs_cpu_single'] = baseline['total_ms']/row['total_ms'] if baseline else ''
        row['parallel_efficiency_vs_cpu_single'] = row['speedup_vs_cpu_single']/int(row['total_workers']) if baseline else ''
    for experiment in ('strong_scaling_single_node', 'weak_scaling_single_node', 'cluster_strong', 'cluster_weak'):
        selected = [row for row in results if row['experiment']==experiment]
        for row in selected:
            candidates = [other for other in selected if other['circuit']==row['circuit'] and other['threads_per_rank']==row['threads_per_rank']]
            baseline = min(candidates, key=lambda other:int(other['mpi_ranks']))
            row['scaling_speedup'] = baseline['total_ms']/row['total_ms']
            resource_factor = int(row['mpi_ranks'])/int(baseline['mpi_ranks'])
            row['scaling_efficiency'] = row['scaling_speedup'] if 'weak' in experiment else row['scaling_speedup']/resource_factor
    dest = ROOT/'results/mpi/summary'/args.run_id
    dest.mkdir(parents=True, exist_ok=True)
    write(dest/'mpi_summary.csv',results)
    categories = {
        'hybrid_summary': lambda r:r['experiment']=='fixed_resources',
        'strong_scaling': lambda r:r['experiment'] in ('strong_scaling_single_node','cluster_strong'),
        'weak_scaling': lambda r:r['experiment'] in ('weak_scaling_single_node','cluster_weak'),
        'scheduling_summary': lambda r:r['experiment'] in ('hierarchical_scheduling','mpi_chunk','two_level_chunks'),
        'communication_summary': lambda r:r['experiment'] in ('communication','reuse'),
        'memory_summary': lambda r:r['experiment'] in ('memory_tiling','reuse','fixed_resources'),
        'heterogeneous_summary': lambda r:False,
        'ablation_summary': lambda r:r['experiment']=='ablation',
    }
    for name, predicate in categories.items():
        write(dest/(name+'.csv'),[row for row in results if predicate(row)])
    best = []
    for circuit in sorted(set(row['circuit'] for row in fixed)):
        eligible = [row for row in fixed if row['circuit']==circuit and int(row['total_workers'])==8]
        if eligible:
            best.append(min(eligible,key=lambda row:row['total_ms']))
    write(dest/'best_config.csv',best)
    report(args.run_id,results,dest)
    print(f'Summarized {len(rows)} measured repeats across {len(results)} configurations: {dest}')


if __name__ == '__main__':
    main()

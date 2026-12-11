"""Selectable-circuit differential benchmark against unmodified ABC simulators.

Run on Linux/WSL. Does not change historical results/mpi datasets.
"""
import argparse
import csv
import datetime
import filecmp
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import statistics
import struct
import subprocess
import sys
import time
import numpy as np

from run_mpi_benchmark import ROOT, available_cpus


def sha(path):
    result=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):result.update(block)
    return result.hexdigest()


def append_csv(path, rows):
    if not rows:return
    exists=path.exists() and path.stat().st_size
    fields=list(rows[0])
    if exists:
        with path.open(newline='') as stream:fields=next(csv.reader(stream))
    with path.open('a',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        if not exists:writer.writeheader()
        writer.writerows(rows)


def catalog(openabc,epfl,dataset):
    items=[]
    if dataset in ('all','openabc') and (openabc/'bench_openabcd').exists():
        for path in sorted((openabc/'bench_openabcd').glob('*.bench')):
            design=path.stem.removesuffix('_orig')
            items.append(dict(id='openabc:'+design,dataset='openabc',design_id=design,
                              variant_id='orig',recipe_id='',step=0,source_path=str(path.resolve())))
    if dataset in ('all','epfl') and epfl.exists():
        files=sorted(epfl.rglob('*.aig'))
        for path in files:
            name=path.stem if sum(p.stem==path.stem for p in files)==1 else path.relative_to(epfl).with_suffix('').as_posix()
            items.append(dict(id='epfl:'+name,dataset='epfl',design_id=path.stem,
                              variant_id='orig',recipe_id='',step=0,source_path=str(path.resolve())))
    return items


def header(path):
    with path.open('rb') as stream:line=stream.readline(4096).decode('ascii').split()
    if len(line)!=6 or line[0]!='aig':raise ValueError('Requires standard binary AIGER header with five counts')
    m,i,l,o,a=map(int,line[1:])
    if l or m!=i+a:raise ValueError('Only normalized combinational AIGER is supported; sequential input is not cut automatically')
    if not i or not o:raise ValueError('At least one PI and PO are required for this ABC API comparison')
    return dict(node_count=1+i+o+a,pi_count=i,po_count=o,gate_count=a)


def run(command, log, timeout=600, cwd=ROOT, environ=None):
    start=time.monotonic()
    result=subprocess.run(list(map(str,command)),cwd=cwd,env=environ,text=True,
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    log.parent.mkdir(parents=True,exist_ok=True)
    log.write_text(result.stdout,encoding='utf-8')
    if result.returncode:raise RuntimeError(f'Exit {result.returncode}: {command}\n{result.stdout[-4000:]}')
    return result.stdout,time.monotonic()-start


def prepare(item,destination,abc,check_conversion):
    destination.mkdir(parents=True,exist_ok=False)
    source=Path(item['source_path'])
    if not source.is_file():raise ValueError('Missing circuit: '+str(source))
    output=destination/'normalized.aig';conversion_ms=0;equivalence='NOT_REQUIRED'
    if source.suffix.lower()=='.aig':shutil.copyfile(source,output)
    elif source.suffix.lower()=='.bench':
        # Fixed local names avoid ABC's command parser interpreting spaces in
        # the caller's Windows/WSL paths. No shell command interpolation.
        shutil.copyfile(source,destination/'original.bench')
        script=destination/'convert.script'
        script.write_text('read_bench original.bench\nstrash\nprint_stats\nwrite_aiger normalized.aig\n')
        text,elapsed=run([abc,'-f','convert.script'],destination/'conversion.log',cwd=destination)
        conversion_ms=elapsed*1000
        if not output.exists():raise ValueError('ABC did not produce AIGER; inspect conversion.log')
        header(output)
        if check_conversion:
            text,_=run([abc,'-c','cec -n original.bench normalized.aig'],destination/'cec.log',cwd=destination)
            if 'Networks are equivalent' not in text:raise ValueError('Conversion CEC did not prove ordinal I/O equivalence')
            equivalence='PASS_ORDER_MATCHED'
    else:raise ValueError('Supported sources: .bench and binary .aig')
    return {**item,**header(output),'aig_path':str(output),'source_sha256':sha(source),
            'aig_sha256':sha(output),'conversion_ms':conversion_ms,'conversion_cec':equivalence}


def mix_array(x):
    with np.errstate(over='ignore'):
        x=x+np.uint64(0x9e3779b97f4a7c15)
        x=(x^(x>>np.uint64(30)))*np.uint64(0xbf58476d1ce4e5b9)
        x=(x^(x>>np.uint64(27)))*np.uint64(0x94d049bb133111eb)
        return x^(x>>np.uint64(31))


def make_input(path,pis,patterns,seed):
    words=(patterns+63)//64
    identity=mix_array(np.arange(words,dtype=np.uint64)+np.uint64(0x3141592653589793))
    with path.open('wb') as stream:
        stream.write(b'AIGIN001'+struct.pack('<QQQ',pis,patterns,words))
        for pi in range(pis):
            values=mix_array(np.uint64(seed)^mix_array(np.uint64(pi))^identity)
            if patterns%64:values[-1]&=np.uint64((1<<(patterns%64))-1)
            stream.write(values.astype('<u8',copy=False).tobytes())


def memory_available():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):return int(line.split()[1])*1024
    raise RuntimeError('Cannot read MemAvailable')


def estimate_bytes(info,patterns,engine,threads=1,tile=8):
    n,i,o=info['node_count'],info['pi_count'],info['po_count'];w=(patterns+63)//64
    overhead=64*1024*1024+n*32
    if engine=='abc-packed':return overhead+(n+2*i+4*o)*w*8
    if engine=='abc-scalar':return overhead+(i+o)*patterns*4+(i+4*o)*w*8
    return overhead+(2*i+4*o)*w*8+n*min(w,tile)*threads*8


def configuration_jobs(args):
    result=[dict(label='abc-packed',engine='abc-packed',threads=1,simd='packed',groups=1,tile=8,ranks=1)]
    if args.include_original_scalar or 'abc-scalar' in args.backends:
        result.append(dict(label='abc-scalar',engine='abc-scalar',threads=1,simd='packed',groups=1,tile=8,ranks=1))
    for backend,simd in [('current-scalar','scalar'),('current-packed','packed'),('current-simd',args.simd),('current-pthread',args.simd)]:
        if backend not in args.backends:continue
        threads=args.threads if backend=='current-pthread' else [1]
        for thread in threads:
            for tile in args.tile_words:
                for group in args.groups if simd=='avx2' else [1]:
                    result.append(dict(label=backend,engine='current',threads=thread,simd=simd,groups=group,tile=tile,ranks=1))
    for spec in args.mpi_config:
        match=re.fullmatch(r'([1-9][0-9]*)x([1-9][0-9]*)',spec)
        if not match:raise ValueError('MPI configuration must be ranks x threads, e.g. 2x4')
        ranks,threads=map(int,match.groups())
        if args.mpi_schedule in ('dynamic','guided') and ranks<2:raise ValueError('Dedicated master needs >=2 ranks')
        for tile in args.tile_words:
            for group in args.groups:
                result.append(dict(label='mpi' if threads==1 else 'hybrid',engine='mpi',ranks=ranks,
                                   threads=threads,simd=args.simd,groups=group,tile=tile))
    return result


def format_rows(records,info,patterns,seed,job,case_id,config_id,input_sha,launcher_wall):
    rows=[]
    for rec in records:
        mpi=job['engine']=='mpi'
        rows.append(dict(case_id=case_id,config_id=config_id,dataset=info['dataset'],design_id=info['design_id'],
            variant_id=info.get('variant_id','orig'),recipe_id=info.get('recipe_id',''),step=info.get('step',0),
            circuit=info['aig_path'],circuit_sha256=info['aig_sha256'],input_sha256=input_sha,
            backend=job['label'],engine=job['engine'],patterns=patterns,seed=seed,mpi_ranks=job['ranks'],
            threads_per_rank=job['threads'],allocated_workers=job['ranks']*job['threads'],
            actual_busy_threads=rec.get('active_compute_workers') if mpi else rec.get('actual_busy_threads'),
            simd=job['simd'],groups=job['groups'],tile_words=job['tile'],
            cpu_policy=rec.get('cpu_policy','fixed'),effective_tile_words=rec.get('effective_tile_words'),
            cpu_min_gate_words=rec.get('cpu_min_gate_words',rec.get('rank_stats',[{}])[0].get('cpu_min_gate_words',131072)),
            effective_workers=rec.get('effective_workers'),
            first_request_ms=rec.get('first_request_ms'),cpu_tuning_total_ms=rec.get('cpu_tuning_total_ms'),
            cpu_tuning_calls=rec.get('cpu_tuning_calls'),cpu_tune_cache_hits=rec.get('cpu_tune_cache_hits'),
            requested_group_block_eligible=job['simd']=='avx2' and job['tile']>=4*job['groups'],
            group_block_eligible=None if mpi else job['simd']=='avx2' and rec.get('effective_tile_words',job['tile'])>=4*job['groups'],
            mpi_schedule=rec.get('mpi_schedule','none'),mpi_chunk=rec.get('mpi_chunk',0),
            thread_schedule=rec.get('thread_schedule','none'),thread_chunk=rec.get('thread_chunk',0),
            repeat_id=rec['repeat_id'],warmup=rec['warmup'],repeats=rec['repeats'],
            node_count=rec['node_count'],gate_count=rec['gate_count'],pi_count=rec['pi_count'],po_count=rec['po_count'],
            depth=rec['depth'],max_level_width=rec['max_level_width'],
            compute_ms=rec['compute_ms'],request_ms=rec['total_ms'],
            output_processing_ms=rec.get('output_processing_ms'),scatter_ms=rec.get('scatter_ms'),
            gather_ms=rec.get('gather_ms'),packing_ms=rec.get('packing_ms'),
            verification_ms=rec.get('verification_ms'),parse_ms=rec.get('parse_ms',rec.get('parsing_ms')),
            input_load_ms=rec.get('input_load_ms'),setup_ms=rec.get('setup_ms'),calibration_ms=rec.get('calibration_ms'),
            launcher_wall_s=launcher_wall,throughput=rec['throughput'],geps=rec['geps'],
            peak_rank_rss_mib=rec.get('peak_rank_rss_mib',rec.get('peak_rss_mib')),
            sum_rank_peak_rss_mib=rec.get('sum_rank_peak_rss_mib',rec.get('peak_rss_mib')),
            current_rss_sum_mib=rec.get('sampled_sum_current_rss_mib',rec.get('current_rss_mib')),
            pss_sum_mib=rec.get('sampled_sum_pss_mib',rec.get('pss_mib')),
            rss_peak_source=rec.get('rss_peak_source','per-rank proc-status-VmHWM'),rusage_peak_rank_rss_mib=rec.get('rusage_peak_rss_mib'),
            communication_ratio=rec.get('communication_ratio'),correctness=rec['correctness'],
            cpu_user_ms=rec.get('cpu_user_ms'),cpu_system_ms=rec.get('cpu_system_ms'),
            effective_cpu_cores=rec.get('effective_cpu_cores'),cpu_utilization_percent=rec.get('cpu_utilization_percent'),
            estimated_intermediate_peak_bytes=rec.get('estimated_intermediate_peak_bytes'),
            output_hash=rec['output_hash'],structure_match=True,status='measured'))
    return rows


def produce_summary(out):
    with (out/'timing.csv').open() as stream:raw=list(csv.DictReader(stream))
    groups={}
    for row in raw:groups.setdefault((row['case_id'],row['config_id']),[]).append(row)
    summary=[]
    metrics=['request_ms','compute_ms','throughput','geps','peak_rank_rss_mib','sum_rank_peak_rss_mib',
             'current_rss_sum_mib','pss_sum_mib','communication_ratio','verification_ms','setup_ms','calibration_ms',
             'output_processing_ms','scatter_ms','gather_ms','packing_ms','parse_ms','input_load_ms',
             'cpu_user_ms','cpu_system_ms','effective_cpu_cores','cpu_utilization_percent',
             'first_request_ms','cpu_tuning_total_ms']
    for (_,config),rows in groups.items():
        row={k:v for k,v in rows[0].items() if k not in metrics and k not in ('repeat_id','output_hash')}
        row['samples']=len(rows)
        for metric in metrics:
            values=[float(r[metric]) for r in rows if r.get(metric,'') not in ('','None')]
            row[metric]=statistics.median(values) if values else ''
        times=[float(r['request_ms']) for r in rows]
        row.update(request_mean_ms=statistics.mean(times),request_stdev_ms=statistics.stdev(times) if len(times)>1 else 0,
                   request_min_ms=min(times),request_max_ms=max(times),request_q25_ms=float(np.percentile(times,25)),request_q75_ms=float(np.percentile(times,75)))
        row['correctness']='PASS' if all(r['correctness']=='PASS' for r in rows) else 'FAIL'
        summary.append(row)
    for row in summary:
        baseline=next((r for r in summary if r['case_id']==row['case_id'] and r['backend']=='abc-packed'),None)
        if baseline is None:
            row.update(speedup_vs_abc_packed='',compute_speedup_vs_abc_packed='',parallel_efficiency='',peak_rss_ratio_vs_abc='')
            continue
        row['speedup_vs_abc_packed']=baseline['request_ms']/row['request_ms']
        row['compute_speedup_vs_abc_packed']=baseline['compute_ms']/row['compute_ms']
        row['parallel_efficiency']=row['speedup_vs_abc_packed']/int(row['allocated_workers'])
        row['peak_rss_ratio_vs_abc']=row['sum_rank_peak_rss_mib']/baseline['sum_rank_peak_rss_mib']
    target=out/'summary.csv'
    if target.exists():target.unlink()  # Derived file only; raw timing is append-only.
    append_csv(target,summary)
    report=['# ABC 原版與目前 backend 比較','',
        '原版指未修改的 Gia_ManSimPatSimOut()，不是自訂 scalar。所有 backends 讀同一份 versioned input file；每次 measured output 與 ABC reference 全量逐 word 比對。',
        '', '| Design | Patterns | Backend | Ranks×threads | Tile | Median request ms | Speedup vs ABC | Sum rank lifetime peak RSS MiB |',
        '|---|---:|---|---|---:|---:|---:|---:|']
    for r in summary:
        speedup=f"{r['speedup_vs_abc_packed']:.3f}" if r['speedup_vs_abc_packed']!='' else 'baseline failed'
        tile='full buffer' if r['backend']=='abc-packed' else 'n/a' if r['backend']=='abc-scalar' else r['tile_words']
        report.append(f"| {r['design_id']} | {r['patterns']} | {r['backend']} | {r['mpi_ranks']}×{r['threads_per_rank']} | {tile} | {r['request_ms']:.6f} | {speedup} | {r['sum_rank_peak_rss_mib']:.3f} |")
    report += ['', '## 測量定義', '',
        '- request：預載入 inputs 到 outputs／tail mask 就緒。ABC 原版保留 API 內 full intermediate allocation；目前版本使用原有 persistent tiled Pool。這是現有 API／backend 對比，不是兩個完全相同 memory policy 的 kernel-only 對比。',
        '- compute_ms：ABC API 或目前 Pool::run() 的呼叫時間；MPI 是最長 rank local computation time，MPI request 另含 scatter／gather／排程。',
        '- I/O、parse、input adaptation、reference generation、setup、verification、結果寫檔不在 request timing 內。Original scalar 額外記 output repacking time。',
        '- Peak RSS 包含 worker process lifetime 的 parse／metadata／verification／warmup；sum rank lifetime peaks 不是同時 job peak，shared pages 可能重複計算，且未加上 mpirun launcher。',
        '- 新比較工具優先使用 /proc/self/status VmHWM（exec 後的 address space high-water），另存 getrusage ru_maxrss；後者可能包含 fork/exec 前 launcher 的 RSS，不能用它的較高 floor 推論 simulator 用量。',
        '- 原版兩個 hot simulator source 與新 backend 都以 -O3 建置，未修改原版程式碼；其他 ABC support 使用本機 libabc.a，版本／hash／flags 見 build provenance。',
        '- CPU utilization 是 getrusage CPU time / request time / configured threads 的估算，短測試有量化誤差；MPI 目前未收集該 CPU-time 指標，欄位留空。',
        '- 檔案轉換 CEC 證明的是 ordinal I/O 電路等價；另外的全輸出 differential comparison 才驗證 simulator。',
        '- Speedup 是同 circuit／patterns／seed 的 ABC single-thread baseline；多 worker 配置同時報 allocated resources 與 efficiency，不解讀為單一 SIMD optimization 收益。',
        '- abc-packed / abc-scalar 不使用目前 backend 的 tile/groups 選項；raw CSV 保留傳入的配置值，圖表/報告標示 full buffer 或 n/a，不能解讀成原版採用了 tiling。',
        '- 這些是實測輸入的 functional agreement，不是所有輸入的形式化等價證明。',
        '', 'Skipped／failed cases 與原因見 status.csv；詳細 per-repeat／rank／thread 與原始 JSONL 在本目錄。']
    (out/'REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--openabc-root',type=Path,default=ROOT.parent/'OpenABC')
    parser.add_argument('--epfl-root',type=Path,default=ROOT/'benchmarks/epfl')
    parser.add_argument('--dataset',choices=['all','openabc','epfl'],default='all')
    parser.add_argument('--list-circuits',action='store_true')
    parser.add_argument('--circuit','--circuits',nargs='+',action='extend')
    parser.add_argument('--all-circuits',action='store_true')
    parser.add_argument('--manifest',type=Path,help='CSV source_path/aig_path resolved relative to this manifest')
    parser.add_argument('--patterns',nargs='+',type=int,default=[4096,65536])
    parser.add_argument('--seeds',nargs='+',type=int,default=[42])
    parser.add_argument('--threads',nargs='+',type=int,default=[min(8,len(os.sched_getaffinity(0)))])
    parser.add_argument('--tile-words',nargs='+',type=int,default=[8])
    parser.add_argument('--groups',nargs='+',type=int,default=[4])
    parser.add_argument('--simd',choices=['avx2','packed'],default='avx2')
    parser.add_argument('--cpu-policy',choices=['fixed','adaptive','autotune'],default='fixed')
    parser.add_argument('--cpu-tune-repeats',type=int,default=3)
    parser.add_argument('--cpu-min-gate-words',type=int,default=131072)
    parser.add_argument('--backends',nargs='+',default=['abc-packed','current-packed','current-simd','current-pthread'],
        choices=['abc-packed','abc-scalar','current-scalar','current-packed','current-simd','current-pthread'])
    parser.add_argument('--include-original-scalar',action='store_true')
    parser.add_argument('--scalar-max-patterns',type=int,default=4096)
    parser.add_argument('--mpi-config',nargs='*',default=[],help='Optional configurations, e.g. 2x4 4x2 8x1')
    parser.add_argument('--mpi-schedule',choices=['static','weighted','dynamic','guided'],default='static')
    parser.add_argument('--mpi-chunk',type=int,default=4)
    parser.add_argument('--thread-schedule',choices=['static','dynamic'],default='dynamic')
    parser.add_argument('--thread-chunk',type=int,default=1)
    parser.add_argument('--warmup',type=int,default=3);parser.add_argument('--repeat',type=int,default=10)
    parser.add_argument('--run-id');parser.add_argument('--no-build',action='store_true')
    parser.add_argument('--skip-conversion-cec',action='store_true')
    parser.add_argument('--memory-budget-mib',type=int,default=1024)
    parser.add_argument('--no-plots',action='store_true')
    parser.add_argument('--summarize',type=Path,help='Regenerate summary/report/plots from existing timing.csv; no simulation')
    args=parser.parse_args()
    if args.summarize:
        folder=args.summarize.resolve()
        if not (folder/'timing.csv').is_file():parser.error('--summarize requires a results directory containing timing.csv')
        summary=produce_summary(folder)
        if not args.no_plots:subprocess.run([sys.executable,str(ROOT/'benchmarks/plot_abc_comparison.py'),'--results',str(folder)],cwd=ROOT,check=True)
        print(f'Summarized {len(summary)} configurations without rerunning simulation: {folder}')
        return
    choices=catalog(args.openabc_root,args.epfl_root,args.dataset)
    if args.list_circuits:
        for item in choices:print(f"{item['id']:<30} {item['source_path']}")
        print(f'{len(choices)} circuits');return
    if args.repeat<1 or args.warmup<0 or not all(0<p<=(1<<34) for p in args.patterns) or not all(t>0 for t in args.threads) or not all(0<=s<(1<<64) for s in args.seeds):
        parser.error('Invalid repeats, patterns, threads or seeds')
    if args.memory_budget_mib<1 or not all(0<t<=1<<20 for t in args.tile_words) or not all(g in (1,2,4,8) for g in args.groups):
        parser.error('Invalid memory budget, tile words or groups')
    if not 1<=args.cpu_tune_repeats<=9 or not 1<=args.cpu_min_gate_words<=1<<30:
        parser.error('Invalid CPU tuning repeats or parallel-work threshold')
    selected=[];lookup={item['id']:item for item in choices}
    if args.all_circuits:selected.extend(choices)
    for value in args.circuit or []:
        if value in lookup:selected.append(lookup[value]);continue
        path=Path(value).expanduser().resolve()
        if not path.is_file():parser.error(f'Unknown circuit {value}; use --list-circuits or a valid path')
        selected.append(dict(id=path.stem,dataset='custom',design_id=path.stem,variant_id='orig',recipe_id='',step=0,source_path=str(path)))
    if args.manifest:
        with args.manifest.open(newline='') as stream:
            for i,row in enumerate(csv.DictReader(stream)):
                value=row.get('source_path') or row.get('aig_path')
                if not value:parser.error('Manifest needs source_path or aig_path')
                path=Path(value)
                if not path.is_absolute():path=args.manifest.resolve().parent/path
                selected.append(dict(id=row.get('id') or f'manifest-{i}',dataset=row.get('dataset') or 'manifest',
                    design_id=row.get('design_id') or path.stem,variant_id=row.get('variant_id') or 'orig',
                    recipe_id=row.get('recipe_id',''),step=row.get('step','0'),source_path=str(path.resolve())))
    if not selected:parser.error('Choose --circuit, --manifest or --all-circuits; list available names with --list-circuits')
    jobs=configuration_jobs(args)
    needed=max(job['threads']*job['ranks'] for job in jobs)
    cpus=available_cpus(needed)
    if len(cpus)<needed:parser.error(f'{needed} workers exceed {len(cpus)} available logical CPUs')
    if not args.no_build:
        command=['bash','scripts/build_compare.sh']+(['--with-mpi'] if args.mpi_config else [])
        subprocess.run(command,cwd=ROOT,check=True)
    binary=ROOT/'build/compare/compare_worker';abc=(ROOT/'abc').resolve()
    if not binary.exists():parser.error('Missing compare_worker; run bash scripts/build_compare.sh')
    provenance=ROOT/'build/compare/build-provenance.txt'
    compiled={}
    if provenance.exists():
        for line in provenance.read_text().splitlines():
            match=re.fullmatch(r'([0-9a-f]{64})\s+(.+)',line)
            if match:compiled[match[2]]=match[1]
    compiled_files=['benchmarks/compare_worker.cpp','include/mpi/cpu_backend.hpp','include/mpi/benchmark_io.hpp',
                    'src/aig/gia/giaSimBase.c','src/aig/gia/giaSim.c','build/compare/compare_worker']
    if args.mpi_config:compiled_files+=['src/mpi/mpi_main.cpp','build/mpi/benchmark_mpi']
    for path in compiled_files:
        if compiled.get(path)!=sha(ROOT/path):parser.error(f'Stale/missing compiled provenance for {path}; rebuild with scripts/build_compare.sh'+(' --with-mpi' if args.mpi_config else ''))
    stamp=args.run_id or datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',stamp):parser.error('Run ID must contain only letters, digits, dot, underscore or hyphen')
    out=ROOT/'results/compare'/stamp;out.mkdir(parents=True,exist_ok=False)
    logs=out/'logs';logs.mkdir()
    source_paths=['benchmarks/compare_worker.cpp','benchmarks/compare_with_abc.py','include/mpi/cpu_backend.hpp',
                  'include/mpi/benchmark_io.hpp','src/mpi/mpi_main.cpp','src/aig/gia/giaSimBase.c','src/aig/gia/giaSim.c','scripts/build_compare.sh']
    snapshots=out/'source_snapshot';snapshots.mkdir()
    source_hashes={}
    for source in source_paths:
        target=snapshots/source;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,target);source_hashes[source]=sha(target)
    if (ROOT/'build/compare/build-provenance.txt').exists():shutil.copyfile(ROOT/'build/compare/build-provenance.txt',out/'build-provenance.txt')
    manifest=dict(run_id=stamp,created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        git_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),source_sha256=source_hashes,
        binary_sha256=sha(binary),cpus=cpus,arguments={k:str(v) if isinstance(v,Path) else v for k,v in vars(args).items()},circuits=[],commands=[],reference_jobs=[])
    for name,path in [('openabc',args.openabc_root),('epfl',args.epfl_root)]:
        probe=subprocess.run(['git','-C',str(path),'rev-parse','HEAD'],text=True,capture_output=True)
        manifest[name+'_commit']=probe.stdout.strip() if probe.returncode==0 else None
    for name,cmd in [('hardware',['lscpu']),('memory',['free','-h']),('numa',['numactl','--hardware'])]:
        run(cmd,logs/(name+'.log'))
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    statuses=[];measured=0
    def status(**kwargs):
        row=dict(case_id=kwargs.get('case_id',''),circuit=kwargs.get('circuit',''),backend=kwargs.get('backend',''),
                 patterns=kwargs.get('patterns',''),status=kwargs['status'],reason=kwargs.get('reason',''))
        append_csv(out/'status.csv',[row]);statuses.append(row)
    for design_index,item in enumerate(selected):
        try:
            info=prepare(item,out/'circuits'/f'{design_index:03d}',abc,not args.skip_conversion_cec)
        except Exception as error:
            status(circuit=item['id'],status='failed-conversion',reason=str(error));print('SKIP',item['id'],str(error),flush=True);continue
        manifest['circuits'].append(info)
        for patterns in args.patterns:
            for seed in args.seeds:
                case_id=f'd{design_index:03d}-p{patterns}-s{seed}'
                directory=out/'cases'/case_id;directory.mkdir(parents=True)
                budget=min(args.memory_budget_mib*1024*1024,memory_available()*.65)
                required=estimate_bytes(info,patterns,'abc-packed')
                if required>budget:
                    status(case_id=case_id,circuit=item['id'],patterns=patterns,status='skipped-memory',reason=f'Original full-word baseline estimate {required/2**20:.1f} MiB exceeds budget {budget/2**20:.1f} MiB; lower patterns')
                    continue
                input_file=directory/'inputs.bin';make_input(input_file,info['pi_count'],patterns,seed);input_sha=sha(input_file)
                expected=directory/'abc-reference.bin';original_meta=directory/'abc-reference.meta'
                common=['--circuit',info['aig_path'],'--patterns',str(patterns),'--input-file',str(input_file),'--seed',str(seed)]
                reference_cmd=['taskset','-c',','.join(map(str,cpus)),str(binary),'--engine','abc-packed',
                    *common,'--simd','packed','--threads','1','--warmup','0','--repeat','1',
                    '--memory-limit-mib',str(args.memory_budget_mib),'--output-file',str(expected),
                    '--metadata-file',str(original_meta),'--json',str(directory/'reference.jsonl')]
                try:
                    _,reference_wall=run(reference_cmd,directory/'reference.log')
                    manifest['reference_jobs'].append(dict(case_id=case_id,command=reference_cmd,input_sha256=input_sha,
                        output_sha256=sha(expected),metadata_sha256=sha(original_meta),launcher_wall_s=reference_wall))
                except Exception as error:
                    status(case_id=case_id,circuit=item['id'],patterns=patterns,status='failed-reference',reason=str(error));continue
                ordered=list(jobs);random.Random(seed+design_index+patterns).shuffle(ordered)
                for config_index,job in enumerate(ordered):
                    config_id=f'{case_id}-c{config_index:03d}'
                    if job['engine']=='abc-scalar' and patterns>args.scalar_max_patterns:
                        status(case_id=case_id,circuit=item['id'],backend=job['label'],patterns=patterns,status='skipped-scalar-limit',reason='Increase --scalar-max-patterns explicitly for expensive scalar comparison');continue
                    if estimate_bytes(info,patterns,job['engine'] if job['engine']!='mpi' else 'current',job['threads']*job['ranks'],job['tile'])>budget:
                        status(case_id=case_id,circuit=item['id'],backend=job['label'],patterns=patterns,status='skipped-memory',reason='Configured engine estimate exceeds budget');continue
                    samples=directory/(config_id+'.jsonl');metadata=directory/(config_id+'.meta');output=directory/(config_id+'.bin')
                    command=['taskset','-c',','.join(map(str,cpus))]
                    if job['engine']=='mpi':command+=['mpirun','--bind-to','none','--nooversubscribe','-np',str(job['ranks']),str(ROOT/'build/mpi/benchmark_mpi')]
                    else:command+=[str(binary),'--engine',job['engine'],'--memory-limit-mib',str(args.memory_budget_mib)]
                    command += common+['--cpu-policy',args.cpu_policy,'--cpu-tune-repeats',str(args.cpu_tune_repeats),'--cpu-min-gate-words',str(args.cpu_min_gate_words),'--reference-file',str(expected),'--output-file',str(output),'--metadata-file',str(metadata),
                        '--threads',str(job['threads']),'--simd',job['simd'],'--groups',str(job['groups']),'--tile-words',str(job['tile']),
                        '--thread-schedule',args.thread_schedule,'--thread-chunk',str(args.thread_chunk),'--warmup',str(args.warmup),'--repeat',str(args.repeat),'--verify','--json',str(samples)]
                    if job['engine']=='mpi':command+=['--mpi-schedule',args.mpi_schedule,'--mpi-chunk',str(args.mpi_chunk)]
                    try:
                        _,elapsed=run(command,directory/(config_id+'.log'),environ={**os.environ,'AIG_RUN_ID':config_id,'AIG_GIT_COMMIT':manifest['git_commit']})
                        records=[json.loads(line) for line in samples.read_text().splitlines()]
                        if len(records)!=args.repeat or any(r['correctness']!='PASS' for r in records):raise RuntimeError('Missing samples or failed differential verification')
                        if not filecmp.cmp(metadata,original_meta,shallow=False):raise RuntimeError('Independent parsers disagree on graph or ordinal PI/PO metadata')
                        if not filecmp.cmp(output,expected,shallow=False):raise RuntimeError('Final full binary output differs from original ABC')
                        rows=format_rows(records,info,patterns,seed,job,case_id,config_id,input_sha,elapsed)
                        rank_rows=[];thread_rows=[]
                        for record in records:
                            if 'rank_stats' in record:
                                for rank in record['rank_stats']:
                                    rank=dict(rank);threads=rank.pop('thread_stats');rank['cpus']=json.dumps(rank['cpus'])
                                    rank_rows.append(dict(config_id=config_id,repeat_id=record['repeat_id'],**rank))
                                    thread_rows.extend(dict(config_id=config_id,repeat_id=record['repeat_id'],rank=rank['rank'],**t) for t in threads)
                            else:thread_rows.extend({'config_id':config_id,'repeat_id':record['repeat_id'],'rank':0,'buffer_bytes':t.get('buffer_bytes',0),**t} for t in record['thread_stats'])
                        append_csv(out/'mpi_rank_stats.csv',rank_rows)
                        append_csv(out/'thread_stats.csv',thread_rows)
                        append_csv(out/'timing.csv',rows)
                        status(case_id=case_id,circuit=item['id'],backend=job['label'],patterns=patterns,status='PASS')
                        measured+=len(records);print(f"PASS {item['id']} patterns={patterns} {job['label']} {job['ranks']}x{job['threads']} tile={job['tile']} G={job['groups']}",flush=True)
                    except Exception as error:
                        status(case_id=case_id,circuit=item['id'],backend=job['label'],patterns=patterns,status='failed',reason=str(error));print('FAIL',config_id,str(error),flush=True)
                    manifest['commands'].append(dict(config_id=config_id,job=job,command=command))
                    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
                if (out/'timing.csv').exists():produce_summary(out)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    if not measured:raise RuntimeError(f'No successful measured samples; inspect {out}/status.csv')
    produce_summary(out)
    if not args.no_plots:
        subprocess.run([sys.executable,str(ROOT/'benchmarks/plot_abc_comparison.py'),'--results',str(out)],cwd=ROOT,check=True)
    print(f'RESULTS={out}; measured samples={measured}; failures={sum(s["status"].startswith("failed") for s in statuses)}')
    if any(s['status'].startswith('failed') for s in statuses):sys.exit(1)


if __name__=='__main__':main()

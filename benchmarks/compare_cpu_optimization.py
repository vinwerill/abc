"""Controlled before/fixed/adaptive comparisons against identical ABC outputs.

Uses frozen pre-change binary and records every invocation and failed setting.
Run sequentially, on the same cpuset, with randomized variant order per case.
"""
import argparse
import csv
import filecmp
import itertools
import json
from pathlib import Path
import random
import shutil
import statistics
import sys

from compare_with_abc import ROOT, available_cpus, make_input, run, sha, estimate_bytes


def write_csv(path, rows):
    if not rows:
        return
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader(); writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--circuit', nargs='+', required=True)
    parser.add_argument('--source-runs', nargs='+', type=Path, required=True)
    parser.add_argument('--before', type=Path, default=ROOT/'build/optimization/before/compare_worker')
    parser.add_argument('--patterns', nargs='+', type=int, default=[4096,65536])
    parser.add_argument('--threads', nargs='+', type=int, default=[8])
    parser.add_argument('--tile-words', nargs='+', type=int, default=[8,64])
    parser.add_argument('--seeds', nargs='+', type=int, default=[42])
    parser.add_argument('--groups', type=int, default=4)
    parser.add_argument('--warmup', type=int, default=5)
    parser.add_argument('--repeat', type=int, default=15)
    parser.add_argument('--keep-matrices',action='store_true',help='Retain verified binary matrices; default deletes reconstructable matrices to bound disk use')
    args = parser.parse_args()
    if not args.run_id or Path(args.run_id).name!=args.run_id or args.run_id in ('.','..'):
        parser.error('Run ID must be a directory name')
    if args.repeat<2 or args.warmup<0 or min(args.patterns+args.threads+args.tile_words)<1:
        parser.error('Invalid measurement sizes')
    out=ROOT/'results/optimization'/args.run_id;out.mkdir(parents=True,exist_ok=False)
    new=ROOT/'build/compare/compare_worker';old=args.before.resolve()
    provenance={}
    for line in (ROOT/'build/compare/build-provenance.txt').read_text().splitlines():
        parts=line.split(None,1)
        if len(parts)==2 and len(parts[0])==64:provenance[parts[1].strip()]=parts[0]
    for path in ['benchmarks/compare_worker.cpp','include/mpi/cpu_backend.hpp','include/mpi/benchmark_io.hpp',
                 'src/aig/gia/giaSimBase.c','src/aig/gia/giaSim.c','build/compare/compare_worker']:
        if provenance.get(path)!=sha(ROOT/path):raise ValueError('Stale compiled provenance: '+path)
    cpus=available_cpus(max(args.threads))
    if len(cpus)<max(args.threads):parser.error('Insufficient CPUs')
    cpus=cpus[:max(args.threads)]
    before_manifest=json.loads((old.parent/'manifest.json').read_text())
    if sha(old)!=before_manifest['build/compare/compare_worker']:
        raise ValueError('Pre-change binary differs from frozen provenance')
    frozen=out/'binaries';frozen.mkdir()
    for label,path in [('before',old),('after',new)]:
        shutil.copy2(path,frozen/label)
    snapshots=out/'source_snapshot';snapshots.mkdir()
    for p in [ROOT/'include/mpi/cpu_backend.hpp',ROOT/'benchmarks/compare_worker.cpp',Path(__file__)]:
        shutil.copy2(p,snapshots/p.name)
    shutil.copy2(old.parent/'cpu_backend.hpp',snapshots/'cpu_backend.before.hpp')
    shutil.copy2(old.parent/'compare_worker.cpp',snapshots/'compare_worker.before.cpp')
    shutil.copy2(old.parent/'manifest.json',out/'before-provenance.json')
    shutil.copy2(old.parent/'build-provenance.txt',out/'before-build-provenance.txt')
    shutil.copy2(ROOT/'build/compare/build-provenance.txt',out/'after-provenance.txt')
    sources={}
    for source_run in args.source_runs:
        manifest=json.loads((source_run/'manifest.json').read_text())
        for circuit in manifest['circuits']:
            sources[circuit['id']]=(circuit,source_run)
    manifest=dict(arguments={k:str(v) if isinstance(v,Path) else [str(x) if isinstance(x,Path) else x for x in v] if isinstance(v,list) else v for k,v in vars(args).items()},
                  cpus=cpus,binary_sha256={label:sha(frozen/label) for label in ['before','after']},
                  sources_sha256={p.name:sha(p) for p in snapshots.iterdir()},cases=[],commands=[])
    raw=[];summaries=[];statuses=[];rng=random.Random(20261211)
    prefix=['taskset','-c',','.join(map(str,cpus))]
    def save():
        (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
        write_csv(out/'timing.csv',raw);write_csv(out/'summary.csv',summaries);write_csv(out/'status.csv',statuses)
    for index,name in enumerate(args.circuit):
        info,source_run=sources[name]
        circuit_dir=out/'circuits'/f'{index:03d}';circuit_dir.mkdir(parents=True)
        circuit=circuit_dir/'normalized.aig';shutil.copy2(info['aig_path'],circuit)
        if sha(circuit)!=info['aig_sha256']:raise ValueError('Circuit source changed')
        for patterns,seed in itertools.product(args.patterns,args.seeds):
            case_id=f'd{index:03d}-p{patterns}-s{seed}';case=out/'cases'/case_id;case.mkdir(parents=True)
            if estimate_bytes(info,patterns,'abc-packed')>1024*1024*1024:
                statuses.append(dict(case_id=case_id,variant='all',status='SKIP_MEMORY',reason='Original baseline estimate exceeds 1024 MiB'));save();continue
            disk_required=max(256*1024*1024,(info['pi_count']+3*info['po_count'])*((patterns+63)//64)*8+64*1024*1024)
            if shutil.disk_usage(out).free<disk_required:raise RuntimeError('Insufficient disk space for next case; completed CSV/JSONL preserved')
            inputs=case/'inputs.bin';make_input(inputs,info['pi_count'],patterns,seed)
            ref=case/'abc-reference.bin';ref_meta=case/'abc-reference.meta'
            common=['--circuit',str(circuit),'--patterns',str(patterns),'--seed',str(seed),'--input-file',str(inputs),
                    '--warmup',str(args.warmup),'--repeat',str(args.repeat)]
            command=prefix+[str(frozen/'after'),'--engine','abc-packed',*common,
                            '--output-file',str(ref),'--metadata-file',str(ref_meta),'--json',str(case/'abc.jsonl')]
            run(command,case/'abc.log');manifest['commands'].append(command)
            abc=[json.loads(x) for x in (case/'abc.jsonl').read_text().splitlines()]
            baseline=statistics.median(x['total_ms'] for x in abc)
            manifest['cases'].append(dict(case_id=case_id,circuit=name,source_run=str(source_run),
                source_manifest_sha256=sha(source_run/'manifest.json'),circuit_sha256=sha(circuit),input_sha256=sha(inputs),reference_sha256=sha(ref),
                patterns=patterns,seed=seed,abc_request_ms=baseline,metadata_sha256=sha(ref_meta)))
            jobs=list(itertools.product(args.threads,args.tile_words,['before','after-fixed','after-adaptive']))
            rng.shuffle(jobs)
            for job_index,(threads,tile,variant) in enumerate(jobs):
                ident=f'{case_id}-c{job_index:03d}';target=case/ident
                binary=frozen/('before' if variant=='before' else 'after')
                command=prefix+[str(binary),'--engine','current',*common,'--threads',str(threads),'--tile-words',str(tile),
                                '--simd','avx2','--groups',str(args.groups),'--reference-file',str(ref),
                                '--output-file',str(target)+'.bin','--metadata-file',str(target)+'.meta','--json',str(target)+'.jsonl']
                if variant!='before':command+=['--cpu-policy','adaptive' if variant=='after-adaptive' else 'fixed']
                manifest['commands'].append(command)
                try:
                    _,wall=run(command,Path(str(target)+'.log'))
                    records=[json.loads(x) for x in Path(str(target)+'.jsonl').read_text().splitlines()]
                    if len(records)!=args.repeat or any(x['correctness']!='PASS' for x in records):raise ValueError('Missing/incorrect samples')
                    if not filecmp.cmp(str(target)+'.bin',ref,shallow=False):raise ValueError('Output mismatch')
                    if not filecmp.cmp(str(target)+'.meta',ref_meta,shallow=False):raise ValueError('Graph metadata mismatch')
                    meta=dict(case_id=case_id,config_id=ident,circuit=name,patterns=patterns,seed=seed,threads=threads,
                              tile_words=tile,groups=args.groups,variant=variant)
                    times=[x['total_ms'] for x in records]
                    summary={**meta,'samples':len(records),'request_ms':statistics.median(times),
                        'request_min_ms':min(times),'request_max_ms':max(times),'request_stdev_ms':statistics.stdev(times),
                        'abc_request_ms':baseline,'speedup_vs_abc':baseline/statistics.median(times),'launcher_wall_s':wall,
                        'correctness':'PASS'}
                    for field in ['compute_ms','peak_rss_mib','effective_cpu_cores','actual_busy_threads','thread_buffer_bytes',
                                  'effective_tile_words','effective_workers','throughput','geps']:
                        values=[x[field] for x in records if field in x]
                        summary[field]=statistics.median(values) if values else (tile if field=='effective_tile_words' else threads if field=='effective_workers' else '')
                    summaries.append(summary)
                    for record in records:
                        raw.append({**meta,**{k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in record.items()}})
                    statuses.append(dict(case_id=case_id,config_id=ident,variant=variant,status='PASS',reason=''))
                    print(f'PASS {name} p{patterns} s{seed} t{threads} T{tile} {variant}: {summary["request_ms"]:.4f} ms',flush=True)
                    if not args.keep_matrices:
                        Path(str(target)+'.bin').unlink();Path(str(target)+'.meta').unlink()
                except Exception as error:
                    statuses.append(dict(case_id=case_id,config_id=ident,variant=variant,status='FAIL',reason=str(error)))
                    print('FAIL',ident,str(error),flush=True)
                    save();raise
                save()
            if not args.keep_matrices:
                for path in [inputs,ref,ref_meta]:path.unlink()
    for row in summaries:
        before=next(x for x in summaries if x['case_id']==row['case_id'] and x['threads']==row['threads'] and x['tile_words']==row['tile_words'] and x['variant']=='before')
        row['speedup_vs_before']=before['request_ms']/row['request_ms']
    save()
    print(f'RESULTS={out}; configurations={len(summaries)}; samples={len(raw)}; non-PASS={sum(x["status"]!="PASS" for x in statuses)}',flush=True)
    if any(x['status']!='PASS' for x in statuses):sys.exit(1)


if __name__=='__main__':main()

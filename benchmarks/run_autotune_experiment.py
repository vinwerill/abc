"""Router/log2: fixed grid, adaptive and cold/cached autotune against ABC."""
import argparse
import csv
import datetime
import filecmp
import itertools
import json
from pathlib import Path
import random
import shutil
import statistics as st
import subprocess
import sys

from compare_with_abc import ROOT, available_cpus, header, make_input, run, sha


def append(path, rows):
    if not rows:return
    exists=path.exists()
    with path.open('a',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]))
        if not exists:w.writeheader()
        w.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run-id',default='autotune-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    p.add_argument('--circuits',nargs='+',choices=['router','log2'],default=['router','log2'])
    p.add_argument('--router-patterns',nargs='+',type=int,default=[4096,65536,1048576])
    p.add_argument('--log2-patterns',nargs='+',type=int,default=[4096,65536,131072])
    p.add_argument('--seeds',nargs='+',type=int,default=[42,43,44])
    p.add_argument('--repeat',type=int,default=15)
    p.add_argument('--tune-repeats',type=int,default=3)
    p.add_argument('--max-threads',type=int,default=8)
    p.add_argument('--max-tile',type=int,default=64)
    p.add_argument('--long-run-requests',type=int,default=1000,help='Also measure cumulative cold+cached cost at 65536 patterns; 0 disables')
    a=p.parse_args()
    if Path(a.run_id).name!=a.run_id or a.run_id in ('.','..'):p.error('Use a simple new run ID')
    if a.repeat<3 or a.max_threads<1 or a.max_tile<1 or a.long_run_requests<0 or not 1<=a.tune_repeats<=9:p.error('Invalid sizes')
    cpus=available_cpus(a.max_threads)
    if len(cpus)<a.max_threads:p.error('Insufficient CPUs')
    binary=ROOT/'build/compare/compare_worker'
    provenance={}
    for line in (ROOT/'build/compare/build-provenance.txt').read_text().splitlines():
        parts=line.split(None,1)
        if len(parts)==2 and len(parts[0])==64:provenance[parts[1].strip()]=parts[0]
    for name in ['build/compare/compare_worker','benchmarks/compare_worker.cpp','include/mpi/cpu_backend.hpp',
                 'include/mpi/benchmark_io.hpp','src/aig/gia/giaSimBase.c','src/aig/gia/giaSim.c']:
        if provenance.get(name)!=sha(ROOT/name):raise RuntimeError('Rebuild stale binary/source: '+name)
    out=ROOT/'results/autotune'/a.run_id;out.mkdir(parents=True,exist_ok=False)
    snapshot=out/'source_snapshot';snapshot.mkdir()
    for name in ['include/mpi/cpu_backend.hpp','benchmarks/compare_worker.cpp',
                 'benchmarks/run_autotune_experiment.py','benchmarks/analyze_autotune.py','src/aig/gia/giaSimBase.c','src/aig/gia/giaSim.c']:
        shutil.copy2(ROOT/name,snapshot/Path(name).name)
    shutil.copy2(ROOT/'build/compare/build-provenance.txt',out/'build-provenance.txt')
    for name,cmd in [('hardware',['lscpu']),('memory',['free','-h'])]:run(cmd,out/(name+'.log'))
    manifest=dict(arguments=vars(a),cpus=cpus,binary_sha256=sha(binary),
        sources_sha256={f.name:sha(f) for f in snapshot.iterdir()},cases=[],commands=[])
    def save():(out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    prefix=['taskset','-c',','.join(map(str,cpus)),str(binary)]
    summaries=[];rng=random.Random(20261211);config_count=0;sample_count=0
    for circuit_index,design in enumerate(a.circuits):
        matches=list((ROOT/'benchmarks/epfl').rglob(design+'.aig'))
        if len(matches)!=1:raise RuntimeError('Expected one EPFL circuit: '+design)
        circuit=out/(design+'.aig');shutil.copy2(matches[0],circuit);info=header(circuit)
        patterns_list=a.router_patterns if design=='router' else a.log2_patterns
        for patterns,seed in itertools.product(patterns_list,a.seeds):
            if shutil.disk_usage(out).free<512*1024*1024:raise RuntimeError('Disk free <512 MiB; completed records retained')
            case_id=f'{design}-p{patterns}-s{seed}';case=out/case_id;case.mkdir()
            inputs=case/'inputs.bin';make_input(inputs,info['pi_count'],patterns,seed)
            ref=case/'reference.bin';metadata=case/'reference.meta'
            common=['--circuit',str(circuit),'--patterns',str(patterns),'--seed',str(seed),'--input-file',str(inputs)]
            command=prefix+['--engine','abc-packed',*common,'--warmup','1','--repeat','3',
                            '--output-file',str(ref),'--metadata-file',str(metadata),'--json',str(case/'abc.jsonl')]
            run(command,case/'abc.log');manifest['commands'].append(command)
            manifest['cases'].append(dict(case_id=case_id,source_path=str(matches[0]),circuit_sha256=sha(circuit),
                input_sha256=sha(inputs),reference_sha256=sha(ref),metadata_sha256=sha(metadata),**info))
            threads=sorted(set(min(t,a.max_threads) for t in [1,2,4,a.max_threads]))
            tiles=sorted(set(min(t,a.max_tile) for t in [4,8,16,a.max_tile]))
            jobs=[('fixed',t,tile) for t,tile in itertools.product(threads,tiles)]
            jobs+=[(policy,a.max_threads,a.max_tile) for policy in ['adaptive','autotune']]
            rng.shuffle(jobs)
            for number,(policy,t,tile) in enumerate(jobs):
                ident=f'{case_id}-c{number:02d}';jsonl=case/(ident+'.jsonl')
                output=case/(ident+'.bin');graph=case/(ident+'.meta')
                command=prefix+['--engine','current',*common,'--reference-file',str(ref),
                    '--output-file',str(output),'--metadata-file',str(graph),'--cpu-policy',policy,
                    '--cpu-tune-repeats',str(a.tune_repeats),'--threads',str(t),'--tile-words',str(tile),
                    '--groups','1','--simd','avx2','--warmup','0' if policy=='autotune' else '5',
                    '--repeat',str(a.repeat+1 if policy=='autotune' else a.repeat),'--json',str(jsonl)]
                manifest['commands'].append(command);save()
                try:
                    run(command,case/(ident+'.log'))
                    records=[json.loads(line) for line in jsonl.read_text().splitlines()]
                    assert len(records)==(a.repeat+1 if policy=='autotune' else a.repeat)
                    assert all(r['correctness']=='PASS' for r in records)
                    assert filecmp.cmp(output,ref,shallow=False) and filecmp.cmp(graph,metadata,shallow=False)
                    warm=records[1:] if policy=='autotune' else records
                    if policy=='autotune':
                        assert not records[0]['cpu_tune_cache_hit'] and records[0]['cpu_tuning_calls']==1
                        assert all(r['cpu_tune_cache_hit'] and r['cpu_tuning_calls']==1 for r in warm)
                        assert warm[-1]['cpu_tune_cache_hits']==a.repeat
                    meta=dict(case_id=case_id,config_id=ident,circuit=design,patterns=patterns,seed=seed,
                              policy=policy,requested_threads=t,requested_tile=tile)
                    flat=[]
                    for r in records:
                        flat.append({**meta,'repeat_id':r['repeat_id'],'request_ms':r['total_ms'],
                            'first_request_ms':r['first_request_ms'],'tuning_total_ms':r['cpu_tuning_total_ms'],
                            'cache_hit':r['cpu_tune_cache_hit'],'effective_workers':r['effective_workers'],
                            'effective_tile':r['effective_tile_words'],'correctness':r['correctness']})
                    append(out/'timing.csv',flat)
                    summary={**meta,'samples':len(records),'steady_samples':len(warm),
                        'steady_ms':st.median(r['total_ms'] for r in warm),
                        'steady_min_ms':min(r['total_ms'] for r in warm),'steady_max_ms':max(r['total_ms'] for r in warm),
                        'first_request_ms':records[0]['first_request_ms'],'tuning_total_ms':records[-1]['cpu_tuning_total_ms'],
                        'effective_workers':records[-1]['effective_workers'],'effective_tile':records[-1]['effective_tile_words'],
                        'cache_hits':records[-1]['cpu_tune_cache_hits'],'calibrations':records[-1]['cpu_tuning_calls'],
                        'peak_rss_mib':st.median(r['peak_rss_mib'] for r in records),
                        'thread_buffer_bytes':records[-1]['thread_buffer_bytes'],'correctness':'PASS'}
                    summaries.append(summary);append(out/'summary.csv',[summary])
                    append(out/'status.csv',[dict(config_id=ident,status='PASS',reason='')])
                    config_count+=1;sample_count+=len(records)
                    print(f'PASS {case_id} {policy} {t}t T{tile}: {summary["steady_ms"]:.4f} ms; tuning {summary["tuning_total_ms"]:.2f} ms',flush=True)
                    output.unlink();graph.unlink()
                except Exception as error:
                    append(out/'status.csv',[dict(config_id=ident,status='FAIL',reason=str(error))]);raise
            inputs.unlink();ref.unlink();metadata.unlink()
    save()
    print(f'RESULTS={out}; {config_count} configurations; {sample_count} CPU samples; all full-output/reference/metadata checks PASS',flush=True)
    # Validate amortization with actual consecutive requests, not only a model.
    manifest['long_run_cases']=[]
    if a.long_run_requests:
        for design,seed in itertools.product(a.circuits,a.seeds):
            if shutil.disk_usage(out).free<512*1024*1024:raise RuntimeError('Disk free <512 MiB; completed records retained')
            allowed=a.router_patterns if design=='router' else a.log2_patterns
            if 65536 not in allowed:continue
            case_id=f'long-{design}-p65536-s{seed}';case=out/case_id;case.mkdir()
            circuit=out/(design+'.aig');info=header(circuit)
            inputs=case/'inputs.bin';make_input(inputs,info['pi_count'],65536,seed)
            ref=case/'reference.bin';metadata=case/'reference.meta'
            common=['--circuit',str(circuit),'--patterns','65536','--seed',str(seed),'--input-file',str(inputs)]
            command=prefix+['--engine','abc-packed',*common,'--warmup','0','--repeat','1',
                '--output-file',str(ref),'--metadata-file',str(metadata),'--json',str(case/'abc.jsonl')]
            run(command,case/'abc.log');manifest['commands'].append(command)
            manifest['long_run_cases'].append(dict(case_id=case_id,input_sha256=sha(inputs),reference_sha256=sha(ref)))
            policies=['adaptive','autotune'];rng.shuffle(policies)
            for policy in policies:
                output=case/(policy+'.bin');graph=case/(policy+'.meta');jsonl=case/(policy+'.jsonl')
                command=prefix+['--engine','current',*common,'--reference-file',str(ref),
                    '--output-file',str(output),'--metadata-file',str(graph),'--cpu-policy',policy,
                    '--cpu-tune-repeats',str(a.tune_repeats),'--threads',str(a.max_threads),'--tile-words',str(a.max_tile),
                    '--groups','1','--simd','avx2','--warmup','0','--repeat',str(a.long_run_requests),'--json',str(jsonl)]
                manifest['commands'].append(command);save();run(command,case/(policy+'.log'))
                records=[json.loads(line) for line in jsonl.read_text().splitlines()]
                assert len(records)==a.long_run_requests and all(r['correctness']=='PASS' for r in records)
                assert filecmp.cmp(output,ref,shallow=False) and filecmp.cmp(graph,metadata,shallow=False)
                if policy=='autotune':assert records[-1]['cpu_tuning_calls']==1 and records[-1]['cpu_tune_cache_hits']==a.long_run_requests-1
                for n in sorted(set(min(n,a.long_run_requests) for n in [1,10,100,a.long_run_requests])):
                    total=sum(r['total_ms'] for r in records[:n])
                    append(out/'amortization.csv',[dict(case_id=case_id,circuit=design,seed=seed,policy=policy,requests=n,
                        total_request_ms=total,mean_request_ms=total/n,tuning_ms=records[-1]['cpu_tuning_total_ms'],
                        selected_threads=records[-1]['effective_workers'],selected_tile=records[-1]['effective_tile_words'])])
                output.unlink();graph.unlink()
                print(f'PASS {case_id} {policy}: {a.long_run_requests} consecutive requests, sum={sum(r["total_ms"] for r in records):.2f} ms',flush=True)
            inputs.unlink();ref.unlink();metadata.unlink()
    save()
    subprocess.run([sys.executable,str(ROOT/'benchmarks/analyze_autotune.py'),'--results',str(out)],check=True,cwd=ROOT)


if __name__=='__main__':main()

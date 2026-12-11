"""Follow up autotune with cheap adaptive parallel-work thresholds."""
import argparse
import csv
import filecmp
import json
from pathlib import Path
import random
import shutil
import statistics as st

from compare_with_abc import ROOT, run, sha, make_input
from run_autotune_experiment import append


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-run',type=Path,required=True)
    p.add_argument('--run-id',required=True)
    p.add_argument('--repeat',type=int,default=15)
    a=p.parse_args()
    if Path(a.run_id).name!=a.run_id or a.run_id in ('.','..') or a.repeat<3:p.error('Invalid run ID/repeats')
    source=a.source_run.resolve();previous=json.loads((source/'manifest.json').read_text())
    old=list(csv.DictReader((source/'summary.csv').open()))
    binary=ROOT/'build/compare/compare_worker'
    compiled={}
    for line in (ROOT/'build/compare/build-provenance.txt').read_text().splitlines():
        parts=line.split(None,1)
        if len(parts)==2 and len(parts[0])==64:compiled[parts[1].strip()]=parts[0]
    for path in ['build/compare/compare_worker','include/mpi/cpu_backend.hpp','benchmarks/compare_worker.cpp']:
        if compiled.get(path)!=sha(ROOT/path):raise RuntimeError('Stale compiled provenance: '+path)
    out=ROOT/'results/autotune'/a.run_id;out.mkdir(parents=True,exist_ok=False)
    snapshot=out/'source_snapshot';snapshot.mkdir()
    for path in ['include/mpi/cpu_backend.hpp','benchmarks/compare_worker.cpp','benchmarks/run_cpu_threshold_experiment.py']:
        shutil.copy2(ROOT/path,snapshot/Path(path).name)
    shutil.copy2(ROOT/'build/compare/build-provenance.txt',out/'build-provenance.txt')
    manifest=dict(source_run=str(source),source_manifest_sha256=sha(source/'manifest.json'),
        binary_sha256=sha(binary),cpus=previous['cpus'],sources_sha256={f.name:sha(f) for f in snapshot.iterdir()},commands=[],cases=[])
    prefix=['taskset','-c',','.join(map(str,previous['cpus'])),str(binary)]
    rng=random.Random(256512);summaries=[];samples=0
    for info in previous['cases']:
        if shutil.disk_usage(out).free<512*1024*1024:raise RuntimeError('Insufficient disk space')
        case_id=info['case_id'];data=[r for r in old if r['case_id']==case_id]
        best=min((r for r in data if r['policy']=='fixed'),key=lambda r:float(r['steady_ms']))
        design=best['circuit'];patterns=int(best['patterns']);seed=int(best['seed'])
        case=out/case_id;case.mkdir();inputs=case/'inputs.bin';ref=case/'reference.bin';metadata=case/'reference.meta'
        make_input(inputs,info['pi_count'],patterns,seed)
        assert sha(inputs)==info['input_sha256']
        common=['--circuit',str(source/(design+'.aig')),'--patterns',str(patterns),'--seed',str(seed),'--input-file',str(inputs)]
        command=prefix+['--engine','abc-packed',*common,'--warmup','0','--repeat','1',
                        '--output-file',str(ref),'--metadata-file',str(metadata),'--json',str(case/'abc.jsonl')]
        run(command,case/'abc.log');manifest['commands'].append(command)
        assert sha(ref)==info['reference_sha256'] and sha(metadata)==info['metadata_sha256']
        jobs=[('fixed-best','fixed',131072,int(best['requested_threads']),int(best['requested_tile']))]
        jobs += [(f'adaptive-{k}k','adaptive',k*1024,previous['arguments']['max_threads'],previous['arguments']['max_tile']) for k in [128,256,512]]
        jobs += [('autotune','autotune',131072,previous['arguments']['max_threads'],previous['arguments']['max_tile'])]
        rng.shuffle(jobs)
        for variant,policy,threshold,threads,tile in jobs:
            output=case/(variant+'.bin');graph=case/(variant+'.meta');jsonl=case/(variant+'.jsonl')
            command=prefix+['--engine','current',*common,'--reference-file',str(ref),
                '--output-file',str(output),'--metadata-file',str(graph),'--cpu-policy',policy,
                '--cpu-min-gate-words',str(threshold),'--threads',str(threads),'--tile-words',str(tile),
                '--simd','avx2','--groups','1','--warmup','0' if policy=='autotune' else '5',
                '--repeat',str(a.repeat+1 if policy=='autotune' else a.repeat),'--json',str(jsonl)]
            manifest['commands'].append(command)
            (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
            try:
                run(command,case/(variant+'.log'))
                rows=[json.loads(line) for line in jsonl.read_text().splitlines()]
                assert len(rows)==(a.repeat+1 if policy=='autotune' else a.repeat)
                assert all(r['correctness']=='PASS' and r['cpu_min_gate_words']==threshold for r in rows)
                assert filecmp.cmp(output,ref,shallow=False) and filecmp.cmp(graph,metadata,shallow=False)
                warm=rows[1:] if policy=='autotune' else rows
                if policy=='autotune':
                    assert rows[0]['cpu_tuning_calls']==1 and not rows[0]['cpu_tune_cache_hit']
                    assert all(r['cpu_tuning_calls']==1 and r['cpu_tune_cache_hit'] for r in warm)
                    assert rows[-1]['cpu_tune_cache_hits']==a.repeat
                summary=dict(case_id=case_id,circuit=design,patterns=patterns,seed=seed,variant=variant,
                    requested_threads=threads,requested_tile=tile,min_gate_words=threshold,samples=len(rows),
                    steady_ms=st.median(r['total_ms'] for r in warm),first_request_ms=rows[0]['first_request_ms'],
                    tuning_ms=rows[-1]['cpu_tuning_total_ms'],selected_threads=rows[-1]['effective_workers'],
                    selected_tile=rows[-1]['effective_tile_words'],correctness='PASS')
                append(out/'summary.csv',[summary]);summaries.append(summary);samples+=len(rows)
                append(out/'status.csv',[dict(case_id=case_id,variant=variant,status='PASS',reason='')])
                print(f'PASS {case_id} {variant}: {summary["steady_ms"]:.4f} ms, {summary["selected_threads"]}t T{summary["selected_tile"]}',flush=True)
                output.unlink();graph.unlink()
            except Exception as error:
                append(out/'status.csv',[dict(case_id=case_id,variant=variant,status='FAIL',reason=str(error))]);raise
        manifest['cases'].append(info);inputs.unlink();ref.unlink();metadata.unlink()
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    lines=['# Adaptive threshold follow-up','',
        'Fresh ABC reference bytes/hashes match phase A. All measured outputs and graph metadata were fully compared. Different binary/source revision from phase A; compare variants within this phase.',
        'Default adaptive threshold remains 128K gate-words. 256K/512K change only the parallel-work threshold; working-set limits remain in force. Fixed-best repeats the offline best phase-A fixed setting; no scan cost included.', '',
        f'{len(summaries)} configurations, {samples} CPU samples; all PASS. Each seed has 15 steady repeats by default; autotune adds a cold first call.', '',
        '| Circuit | Patterns | Fixed best ms | Adaptive128K ms | Adaptive256K ms | Adaptive512K ms | Autotune cached ms | Tune ms |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for design,patterns in sorted(set((r['circuit'],r['patterns']) for r in summaries)):
        med=lambda v,f='steady_ms':st.median(r[f] for r in summaries if r['circuit']==design and r['patterns']==patterns and r['variant']==v)
        values=[med(v) for v in ['fixed-best','adaptive-128k','adaptive-256k','adaptive-512k','autotune']]
        lines.append(f'| {design} | {patterns} | '+' | '.join(f'{v:.5f}' for v in values)+f' | {med("autotune","tuning_ms"):.2f} |')
    lines+=['','See summary.csv for every seed, selected worker/tile, cold cost and regression. These are exploratory thresholds, not universal optima. Process startup/parsing/verification excluded; single-node WSL.']
    (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    print(f'RESULTS={out}; {len(summaries)} configs, {samples} CPU samples PASS')


if __name__=='__main__':main()

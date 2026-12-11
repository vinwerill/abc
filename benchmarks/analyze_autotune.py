"""Cold cost, steady latency and amortization of the router/log2 tuner."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics as st

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def crossover(base,tuned):
    saving=float(base['steady_ms'])-float(tuned['steady_ms'])
    if saving<=0:return None
    extra=float(tuned['first_request_ms'])-float(base['first_request_ms'])
    return 1+math.ceil(max(0,extra)/saving)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--results',type=Path,required=True)
    a=p.parse_args();out=a.results
    rows=list(csv.DictReader((out/'summary.csv').open()))
    long_rows=list(csv.DictReader((out/'amortization.csv').open())) if (out/'amortization.csv').exists() else []
    manifest=json.loads((out/'manifest.json').read_text())
    paired=[]
    for case in manifest['cases']:
        data=[r for r in rows if r['case_id']==case['case_id']]
        if not data:continue
        auto=next(r for r in data if r['policy']=='autotune')
        adaptive=next(r for r in data if r['policy']=='adaptive')
        fixed=next(r for r in data if r['policy']=='fixed' and r['requested_threads']==auto['requested_threads'] and r['requested_tile']==auto['requested_tile'])
        best=min((r for r in data if r['policy']=='fixed'),key=lambda r:float(r['steady_ms']))
        paired.append(dict(case_id=case['case_id'],circuit=auto['circuit'],patterns=int(auto['patterns']),seed=int(auto['seed']),
            fixed_ms=float(fixed['steady_ms']),adaptive_ms=float(adaptive['steady_ms']),autotune_ms=float(auto['steady_ms']),
            best_fixed_ms=float(best['steady_ms']),tuning_ms=float(auto['tuning_total_ms']),first_autotune_ms=float(auto['first_request_ms']),
            first_adaptive_ms=float(adaptive['first_request_ms']),first_fixed_ms=float(fixed['first_request_ms']),
            selected_threads=int(auto['effective_workers']),selected_tile=int(auto['effective_tile']),
            best_fixed_threads=int(best['requested_threads']),best_fixed_tile=int(best['requested_tile']),
            speedup_vs_fixed=float(fixed['steady_ms'])/float(auto['steady_ms']),
            speedup_vs_adaptive=float(adaptive['steady_ms'])/float(auto['steady_ms']),
            speedup_vs_best_fixed=float(best['steady_ms'])/float(auto['steady_ms']),
            crossover_fixed=crossover(fixed,auto),crossover_adaptive=crossover(adaptive,auto)))
    with (out/'paired.csv').open('w',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(paired[0]));w.writeheader();w.writerows(paired)
    lines=['# Router/log2 autotune experiment','',
        'Fixed/adaptive/autotune use identical actual input files and normalized AIGs. Every measured output is fully checked against fresh unmodified ABC packed output; final graph and output files are compared byte-for-byte.',
        'Fixed and adaptive: five warmups then measured requests. Autotune: first measured call includes calibration, followed by the same number of cached requests. Steady figures exclude this first call; its cost is reported separately.',
        'Process startup, circuit parsing and input loading are excluded from request time. Calibration includes candidate runs, allocation, output checks and clearing trial buffers. Cache is in-memory per Pool, keyed by local word count, not persisted across processes.',
        'The fixed-grid best is chosen offline per seed and excludes scanning cost; it is an optimistic manual-tuning reference.', '',
        f'CPU configurations: {len(rows)}; CPU measured samples including cold autotune calls: {sum(int(r["samples"]) for r in rows)}. Fresh ABC reference samples: {3*len(manifest["cases"])}.', '',
        '## Three-seed steady latency (median of seed medians)', '',
        '| Circuit | Patterns | Fixed max ms | Adaptive ms | Autotune ms | Offline best fixed ms | Autotune calibration ms | Selected workers/tile by seed |',
        '|---|---:|---:|---:|---:|---:|---:|---|']
    keys=sorted(set((r['circuit'],r['patterns']) for r in paired))
    for circuit,patterns in keys:
        group=sorted([r for r in paired if r['circuit']==circuit and r['patterns']==patterns],key=lambda r:r['seed'])
        med=lambda field:st.median(r[field] for r in group)
        settings=', '.join(f"s{r['seed']}:{r['selected_threads']}/T{r['selected_tile']}" for r in group)
        lines.append(f'| {circuit} | {patterns} | {med("fixed_ms"):.5f} | {med("adaptive_ms"):.5f} | {med("autotune_ms"):.5f} | {med("best_fixed_ms"):.5f} | {med("tuning_ms"):.2f} | {settings} |')
    lines+=['','## Per-seed cold cost and break-even', '',
        'Model: B_first + (N-1)*B_steady versus T_first + (N-1)*T_steady. Break-even is the first integer N after which tuned wins under constant observed steady latencies. Blank = no steady advantage; not a measured guarantee or confidence bound.', '',
        '| Case | First fixed ms | First adaptive ms | First autotune ms | Tune ms | Speedup vs adaptive | Break-even vs fixed | Break-even vs adaptive |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in paired:
        lines.append(f"| {r['case_id']} | {r['first_fixed_ms']:.3f} | {r['first_adaptive_ms']:.3f} | {r['first_autotune_ms']:.3f} | {r['tuning_ms']:.3f} | {r['speedup_vs_adaptive']:.2f}x | {r['crossover_fixed'] or ''} | {r['crossover_adaptive'] or ''} |")
    for design in sorted(set(r['circuit'] for r in paired)):
        patterns=sorted(set(r['patterns'] for r in paired if r['circuit']==design))
        fig,axes=plt.subplots(1,2,figsize=(13,5))
        positions=np.arange(len(patterns));width=.2
        for index,(field,label) in enumerate([('fixed_ms','Fixed max'),('adaptive_ms','Adaptive'),('autotune_ms','Autotune cached'),('best_fixed_ms','Offline best fixed')]):
            values=[];low=[];high=[]
            for pattern in patterns:
                data=[r[field] for r in paired if r['circuit']==design and r['patterns']==pattern]
                mid=st.median(data);values.append(mid);low.append(mid-min(data));high.append(max(data)-mid)
            axes[0].bar(positions+(index-1.5)*width,values,width,yerr=[low,high],capsize=3,label=label)
        axes[0].set_xticks(positions,[f'{x:,}' for x in patterns]);axes[0].set(xlabel='Patterns',ylabel='Steady request time (ms)',yscale='log');axes[0].legend(fontsize=8)
        for field,label in [('fixed_ms','Fixed max'),('adaptive_ms','Adaptive'),('autotune_ms','Autotune')]:
            pattern=65536 if 65536 in patterns else patterns[len(patterns)//2]
            group=[r for r in paired if r['circuit']==design and r['patterns']==pattern]
            first_field={'fixed_ms':'first_fixed_ms','adaptive_ms':'first_adaptive_ms','autotune_ms':'first_autotune_ms'}[field]
            count=np.logspace(0,5,150)
            cost=np.array([st.median(r[first_field]+(n-1)*r[field] for r in group) for n in count])
            color={'fixed_ms':'C0','adaptive_ms':'C1','autotune_ms':'C2'}[field]
            axes[1].plot(count,cost/count,label=label,color=color)
        for policy in ['adaptive','autotune']:
            measured=[r for r in long_rows if r['circuit']==design and r['policy']==policy]
            if measured:
                ns=sorted(set(int(r['requests']) for r in measured))
                axes[1].scatter(ns,[st.median(float(r['mean_request_ms']) for r in measured if int(r['requests'])==n) for n in ns],
                    marker='x',s=55,label=policy+' measured',color='C1' if policy=='adaptive' else 'C2')
        axes[1].set(xscale='log',yscale='log',xlabel='Requests in same Pool',ylabel='Average request cost (ms)',title=f'Amortization at {pattern:,} patterns');axes[1].legend(fontsize=8)
        for ax in axes:ax.grid(axis='y',alpha=.2)
        fig.suptitle(f'EPFL {design}: cold calibration versus cached requests')
        fig.text(.01,.01,'Bars: median of seed medians; error bars: seed min/max. Right lines: model; x markers: actual consecutive-request costs.',fontsize=9)
        fig.tight_layout(rect=(0,.04,1,.95))
        for extension in ['png','svg']:fig.savefig(out/f'{design}.{extension}',dpi=200)
        plt.close(fig);lines+=['',f'## {design}', '',f'![{design}]({design}.png)']
    if long_rows:
        lines+=['','## Actual consecutive requests at 65,536 patterns','',
            'Each process starts cold, then reuses one Pool. Costs sum measured request intervals including first calibration, excluding between-request JSONL I/O and reference verification.', '',
            '| Circuit | Requests | Adaptive total ms | Autotune total ms | Ratio adaptive / autotune |',
            '|---|---:|---:|---:|---:|']
        for design,n in sorted(set((r['circuit'],int(r['requests'])) for r in long_rows)):
            med=lambda policy:st.median(float(r['total_request_ms']) for r in long_rows if r['circuit']==design and int(r['requests'])==n and r['policy']==policy)
            b,t=med('adaptive'),med('autotune');lines.append(f'| {design} | {n} | {b:.3f} | {t:.3f} | {b/t:.2f}x |')
        lines+=['',f'Additional long-run CPU samples: {len(manifest["long_run_cases"])*2*manifest["arguments"]["long_run_requests"]}. Additional original ABC reference samples: {len(manifest["long_run_cases"])}.']
        observed=[]
        lines+=['','### Observed break-even within the measured sequence','',
            'First request count after the last observed cumulative loss, within the recorded sequence only. Blank means no sustained recovery within this sequence; it does not mean recovery is impossible later.', '',
            '| Circuit | Seed | Requests measured | Observed break-even |', '|---|---:|---:|---:|']
        for case in manifest['long_run_cases']:
            folder=out/case['case_id']
            base=[json.loads(line) for line in (folder/'adaptive.jsonl').read_text().splitlines()]
            tuned=[json.loads(line) for line in (folder/'autotune.jsonl').read_text().splitlines()]
            assert len(base)==len(tuned)
            btotal=ttotal=0;last_loss=0
            for n,(b,t) in enumerate(zip(base,tuned),1):
                btotal+=b['total_ms'];ttotal+=t['total_ms']
                if ttotal>btotal:last_loss=n
            recovered=last_loss+1 if last_loss<len(base) else None
            circuit=case['case_id'].split('-')[1];seed=base[0]['seed']
            observed.append(dict(circuit=circuit,seed=seed,requests_measured=len(base),observed_break_even=recovered,
                adaptive_total_ms=btotal,autotune_total_ms=ttotal))
            lines.append(f'| {circuit} | {seed} | {len(base)} | {recovered or ""} |')
        with (out/'observed_break_even.csv').open('w',newline='') as stream:
            w=csv.DictWriter(stream,fieldnames=list(observed[0]));w.writeheader();w.writerows(observed)
    lines+=['','## Limits','','- Single-node WSL, no hardware cache/bandwidth counters; no multi-node speedup claim.',
        '- Calibration uses a bounded candidate grid, 32 MiB multiworker intermediate budget, three shuffled timing rounds by default and a short pilot-derived batch (max 64 requests).',
        '- Within 5% of best calibration score, prefer fewer workers then smaller tile. This is a noise/overhead heuristic, not a confidence test.',
        '- Cache is bounded to eight local word counts, FIFO eviction; changing Pool/circuit/options/CPU allocation constructs a new cache. Frequency/load changes do not trigger re-tuning automatically.',
        '- VmHWM includes calibration peaks; clearing trial buffers does not lower the historical peak.',
        '- Results vary by seed/process/system state. All losses and raw candidate traces remain in summary.csv, paired.csv and per-case JSONL.','']
    (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    (out/'analysis_manifest.json').write_text(json.dumps(dict(summary_sha256=hashlib.sha256((out/'summary.csv').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),indent=2))
    (out/'analyze_autotune.py').write_bytes(Path(__file__).read_bytes())
    print('REPORT='+str(out/'REPORT.md'))


if __name__=='__main__':main()

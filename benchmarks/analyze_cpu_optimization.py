"""Report before/fixed/adaptive timings, including every measured regression."""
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


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs',nargs='+',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for run in a.runs:
        with (run/'summary.csv').open() as stream:
            rows.extend(dict(r,run=run.name) for r in csv.DictReader(stream))
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with (a.out/'all_summary.csv').open('w',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=fields);w.writeheader();w.writerows(rows)
    inputs={str(run/'summary.csv'):hashlib.sha256((run/'summary.csv').read_bytes()).hexdigest() for run in a.runs}
    (a.out/'analysis_manifest.json').write_text(json.dumps(dict(inputs_sha256=inputs,script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),indent=2))
    (a.out/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    lines=['# CPU optimization measurements','','Request = loaded inputs through packed outputs/tail masking; parsing, verification, startup excluded.',
           'All measured variants were checked word-for-word against original ABC and byte-for-byte graph metadata.',
           'Each process has warmups and repeats; variant order is deterministically shuffled. Processes run sequentially.',
           'Before = frozen pre-change binary; after-fixed = rebuilt fixed policy; after-adaptive = explicit optimized adaptive policy. See source snapshots for the implementation of each iteration.',
           'Speedup below compares the same run/circuit/seed/requested tile/threads/groups. Values near 1 may be noise.', '']
    lines+=['| Run | Variant | Configs | >1.10x | <0.90x | Geometric mean speedup |', '|---|---|---:|---:|---:|---:|']
    for run in a.runs:
        for variant in ['after-fixed','after-adaptive']:
            subset=[r for r in rows if r['run']==run.name and r['variant']==variant]
            ratios=[float(r['speedup_vs_before']) for r in subset]
            lines.append(f'| {run.name} | {variant} | {len(subset)} | {sum(x>1.1 for x in ratios)} | {sum(x<.9 for x in ratios)} | {math.exp(st.mean(math.log(x) for x in ratios)):.3f}x |')
    lines+=['','The 10% cutoffs are descriptive thresholds, not significance tests. Grid configurations and seeds carry equal weight in these geometric means.',
            '', '## Adaptive upper bounds vs manual tuning', '',
            'This compares adaptive requested 8 workers/T64 with the best sampled before setting for each seed. It separates automatic configuration benefits from claims of a faster kernel. Values are medians of seed medians.', '',
            '| Run | Circuit | Patterns | Best sampled before ms | Adaptive max8/T64 ms | Ratio best-before / adaptive |',
            '|---|---|---:|---:|---:|---:|']
    for run,circuit,patterns in sorted(set((r['run'],r['circuit'],r['patterns']) for r in rows if 'focus' in r['run'])):
        data=[r for r in rows if r['run']==run and r['circuit']==circuit and r['patterns']==patterns]
        seeds=sorted(set(r['seed'] for r in data));before=[];adaptive=[]
        for seed in seeds:
            before.append(min(float(r['request_ms']) for r in data if r['seed']==seed and r['variant']=='before'))
            adaptive.append(next(float(r['request_ms']) for r in data if r['seed']==seed and r['variant']=='after-adaptive' and r['threads']=='8' and r['tile_words']=='64'))
        b,d=st.median(before),st.median(adaptive)
        lines.append(f'| {run} | {circuit} | {patterns} | {b:.5f} | {d:.5f} | {b/d:.2f}x |')
    lines+=[
            '', '## All paired results', '',
            '| Run | Circuit | Patterns | Seed | Threads max | Tile max | G | Before ms | Fixed ms | Adaptive ms | Fixed speedup | Adaptive speedup | Adaptive workers / tile |',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    keys=sorted(set((r['run'],r['circuit'],int(r['patterns']),int(r['seed']),int(r['threads']),int(r['tile_words']),int(r['groups'])) for r in rows))
    for key in keys:
        subset=[r for r in rows if (r['run'],r['circuit'],int(r['patterns']),int(r['seed']),int(r['threads']),int(r['tile_words']),int(r['groups']))==key]
        by={r['variant']:r for r in subset}
        b,f,d=[by[v] for v in ['before','after-fixed','after-adaptive']]
        lines.append('| '+' | '.join(map(str,key))+f" | {float(b['request_ms']):.5f} | {float(f['request_ms']):.5f} | {float(d['request_ms']):.5f} | {float(f['speedup_vs_before']):.2f}x | {float(d['speedup_vs_before']):.2f}x | {d['effective_workers']} / {d['effective_tile_words']} |")
    for circuit,pattern in sorted(set((r['circuit'],int(r['patterns'])) for r in rows if 'focus' in r['run'])):
        data=[r for r in rows if r['circuit']==circuit and int(r['patterns'])==pattern and 'focus' in r['run']]
        settings=sorted(set((int(r['threads']),int(r['tile_words'])) for r in data))
        fig,ax=plt.subplots(figsize=(12,5.5));positions=np.arange(len(settings));width=.25
        for offset,(variant,label) in enumerate([('before','Before'),('after-fixed','After fixed'),('after-adaptive','After adaptive')]):
            values=[];low=[];high=[]
            for t,tile in settings:
                times=[float(r['request_ms']) for r in data if r['variant']==variant and int(r['threads'])==t and int(r['tile_words'])==tile]
                mid=st.median(times);values.append(mid);low.append(mid-min(times));high.append(max(times)-mid)
            ax.bar(positions+(offset-1)*width,values,width,yerr=[low,high],capsize=3,label=label)
        ax.set_xticks(positions,[f'{t} threads\nT{tile}' for t,tile in settings]);ax.set_ylabel('Request time (ms; median of seed medians)')
        ax.set_title(f'{circuit} | {pattern:,} patterns | G{data[0]["groups"]}')
        if max(float(r['request_ms']) for r in data)/min(float(r['request_ms']) for r in data)>15:ax.set_yscale('log')
        ax.grid(axis='y',alpha=.2);ax.legend()
        fig.text(.01,.01,'Bars: median of seed medians; error bars: their min/max. Adaptive settings are upper bounds, not fixed worker/tile counts.',fontsize=9)
        fig.tight_layout(rect=(0,.04,1,1));name=circuit.replace(':','-')+f'-p{pattern}'
        for extension in ['png','svg']:fig.savefig(a.out/f'{name}.{extension}',dpi=200)
        plt.close(fig);lines+=['',f'## {circuit}, {pattern} patterns','',f'![Before/after]({name}.png)']
    lines+=['','## Limits','','- Single-node WSL; physical P/E-core placement and multi-node scaling are not established.',
            '- No supported hardware perf counters; no measured cache-miss or DRAM-bandwidth claims.',
            '- Peak RSS is process lifetime VmHWM including setup/reference/verification; retained buffer capacity can exceed the current adaptive plan.',
            '- Adaptive constants are conservative heuristics, not measured physical cache sizes or universal optima.',
            '- Original ABC timings are recorded per case in manifests. Functional checks cover tested inputs, not all input combinations.','']
    (a.out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    print(f'Analyzed {len(rows)} configurations; {sum(int(r["samples"]) for r in rows)} measured samples: {a.out}')


if __name__=='__main__':main()

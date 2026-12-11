"""Plots actual ABC-vs-current comparison CSVs, one set per circuit/workload."""
import argparse
import csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--results',type=Path,required=True)
    args=parser.parse_args();out=args.results.resolve();figures=out/'figures';figures.mkdir(exist_ok=True)
    with (out/'summary.csv').open() as stream:rows=list(csv.DictReader(stream))
    files=[]
    for case in sorted(set(r['case_id'] for r in rows)):
        group=[r for r in rows if r['case_id']==case]
        labels=[f"{r['backend']}\n{r['mpi_ranks']}r×{r['threads_per_rank']}t "+
                ('full buffer' if r['backend']=='abc-packed' else 'scalar' if r['backend']=='abc-scalar' else f"T{r['tile_words']} G{r['groups']}") for r in group]
        title=f"{group[0]['dataset']}:{group[0]['design_id']} | {int(group[0]['patterns']):,} patterns | seed {group[0]['seed']}"
        colors=['#555555' if r['backend'].startswith('abc-') else '#377eb8' if int(r['mpi_ranks'])==1 else '#e68613' for r in group]
        for metric,ylabel,name in [('request_ms','Median request time (ms), IQR','latency'),
                                  ('speedup_vs_abc_packed','Speedup vs ABC original packed (single thread)','speedup'),
                                  ('sum_rank_peak_rss_mib','Sum of process-lifetime rank peak RSS (MiB)','memory'),
                                  ('throughput','Patterns / second','throughput')]:
            if any(r[metric]=='' for r in group):continue
            values=np.array([float(r[metric]) for r in group]);x=np.arange(len(group))
            errors=None
            if metric=='request_ms':errors=np.array([[float(r[metric])-float(r['request_q25_ms']) for r in group],
                                                    [float(r['request_q75_ms'])-float(r[metric]) for r in group]])
            fig,ax=plt.subplots(figsize=(max(8,min(20,len(group)*.9)),5.5))
            ax.bar(x,values,color=colors,yerr=errors,capsize=3)
            if metric=='request_ms' and values.max()/max(values.min(),1e-12)>100:ax.set_yscale('log')
            if metric=='speedup_vs_abc_packed':ax.axhline(1,color='black',linestyle='--',linewidth=1)
            ax.set_xticks(x,labels,rotation=35,ha='right');ax.set_ylabel(ylabel);ax.set_title(title);ax.grid(axis='y',alpha=.2)
            footnote='Resources vary as labelled. RSS includes setup/verification; sum of rank peaks is not simultaneous job peak.'
            fig.text(.01,.01,footnote,fontsize=8,color='#555555');fig.tight_layout(rect=(0,.04,1,1))
            stem=f'{case}_{name}'
            for extension in ('png','svg'):fig.savefig(figures/(stem+'.'+extension),dpi=220)
            plt.close(fig);files.append(dict(case_id=case,metric=metric,png=stem+'.png',svg=stem+'.svg'))
    with (figures/'index.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['case_id','metric','png','svg']);writer.writeheader();writer.writerows(files)
    report=out/'REPORT.md'
    if report.exists():
        text=report.read_text(encoding='utf-8');marker='\n## 圖表\n'
        if marker in text:text=text.split(marker)[0].rstrip()+'\n'
        text+=marker+'\nPNG／SVG 均由本次 summary.csv 產生，PNG 為 220 DPI。\n\n'
        for item in files:
            if item['metric']=='request_ms':text+=f"![{item['case_id']} request latency](figures/{item['png']})\n\n"
        report.write_text(text,encoding='utf-8')
    print(f'Generated {len(files)} PNG/SVG pairs in {figures}')


if __name__=='__main__':main()

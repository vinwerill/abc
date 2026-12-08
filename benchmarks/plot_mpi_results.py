"""Publication-friendly static figures; unmeasured experiments are marked Pending."""
import argparse
import csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from run_mpi_benchmark import ROOT

COLORS = ['#377eb8','#ff7f00','#4daf4a','#984ea3','#e41a1c','#a65628']
plt.rcParams.update({'axes.prop_cycle':plt.cycler(color=COLORS), 'font.size':10,
                     'axes.spines.top':False, 'axes.spines.right':False})


def load(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def f(row, key):
    return float(row[key])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    summary = load(ROOT/'results/mpi/summary'/args.run_id/'mpi_summary.csv')
    raw = load(ROOT/'results/mpi/raw'/args.run_id/'timing.csv')
    ranks = load(ROOT/'results/mpi/raw'/args.run_id/'rank_stats.csv')
    dest = ROOT/'results/mpi/figures'/args.run_id
    dest.mkdir(parents=True, exist_ok=True)
    index = []

    def choose(experiment, circuit=None):
        return [r for r in summary if r['experiment']==experiment and
                (circuit is None or Path(r['circuit']).stem==circuit)]

    def save(fig, number, name, status='Measured'):
        surface='single WSL node' if not any(r['experiment'].startswith('cluster_') for r in summary) else 'cluster run; nodes/resources in CSV'
        fig.text(.01,.005,f'{args.run_id} | {status} | {surface}; resources per label',fontsize=7,color='#555555')
        fig.tight_layout(rect=(0,.035,1,1))
        stem = f'{number:02d}_{name}'
        fig.savefig(dest/(stem+'.png'),dpi=220)
        fig.savefig(dest/(stem+'.svg'))
        plt.close(fig)
        index.append({'figure':stem,'status':status})

    def pending(number,name,reason):
        fig,ax=plt.subplots(figsize=(8,3))
        ax.axis('off');ax.text(.5,.6,'Pending / Not applicable',ha='center',fontsize=18)
        ax.text(.5,.3,reason,ha='center',wrap=True,fontsize=11)
        save(fig,number,name,'Pending')

    def bar(number,name,rows,key,label,labels,title):
        if not rows:
            return pending(number,name,'No measured data in this run.')
        fig,ax=plt.subplots(figsize=(max(7,min(14,len(rows)*.8)),4.5))
        x=np.arange(len(rows));y=[f(r,key) for r in rows]
        errors=None
        if key=='total_ms' and all('total_q25_ms' in r for r in rows):
            errors=np.array([[f(r,key)-f(r,'total_q25_ms') for r in rows],
                             [f(r,'total_q75_ms')-f(r,key) for r in rows]])
        ax.bar(x,y,yerr=errors,capsize=3,color=[COLORS[i%len(COLORS)] for i in x])
        ax.set_xticks(x,labels,rotation=30,ha='right');ax.set_ylabel(label);ax.set_title(title)
        ax.grid(axis='y',alpha=.2)
        save(fig,number,name)

    fixed = [r for r in choose('fixed_resources','multiplier') if int(r['total_workers'])==8]
    fixed.sort(key=lambda r:(r['implementation'],int(r['mpi_ranks'])))
    labels=[f"{r['implementation']}\n{r['mpi_ranks']}r x {r['threads_per_rank']}t" for r in fixed]
    bar(1,'execution_time',fixed,'total_ms','Median request time (ms)',labels,'Multiplier, 65,536 patterns, 8 allocated logical CPUs (IQR)')
    bar(2,'max_rank_memory',fixed,'peak_rank_rss_mib','Process-lifetime peak RSS (MiB)',labels,'Maximum rank peak RSS; includes verification/setup')

    def scaling(number,name,experiment,key,ylabel):
        rows=choose(experiment)
        if not rows and experiment=='strong_scaling_single_node':rows=choose('cluster_strong')
        if not rows and experiment=='weak_scaling_single_node':rows=choose('cluster_weak')
        if not rows:return pending(number,name,'No measured scaling data.')
        fig,ax=plt.subplots(figsize=(7,4.5))
        for circuit in sorted(set(r['circuit'] for r in rows)):
            group=sorted([r for r in rows if r['circuit']==circuit],key=lambda r:int(r['mpi_ranks']))
            ax.plot([int(r['mpi_ranks']) for r in group],[f(r,key) for r in group],'-o',label=Path(circuit).stem)
        ax.set_xlabel('MPI ranks (fixed threads/rank; nodes in CSV)');ax.set_ylabel(ylabel)
        ax.set_title(name.replace('_',' '));ax.grid(alpha=.2);ax.legend()
        save(fig,number,name)
    scaling(3,'strong_scaling','strong_scaling_single_node','scaling_speedup','Speedup vs MPI 1 rank')
    scaling(4,'weak_scaling','weak_scaling_single_node','scaling_efficiency','Weak efficiency; 16,384 patterns/rank')
    scaling(5,'parallel_efficiency','strong_scaling_single_node','scaling_efficiency','Strong efficiency (rank resource factor)')
    scaling(6,'throughput','strong_scaling_single_node','throughput','Patterns / second')
    if fixed:
        fig,ax=plt.subplots(figsize=(8,4.5));x=np.arange(len(fixed))
        ax.bar(x,[f(r,'compute_ms') for r in fixed],width=.4,label='Max-rank compute')
        api=[(f(r,'scatter_ms')+f(r,'gather_ms')) for r in fixed]
        ax.bar(x+.4,api,width=.4,label='Scatter max + gather max (diagnostic)')
        ax.set_xticks(x+.2,labels,rotation=25,ha='right');ax.set_ylabel('Median stage time (ms)')
        ax.set_title('Stage maxima are not additive wall-time components');ax.legend()
        save(fig,7,'compute_and_communication')
        fig,ax=plt.subplots(figsize=(9,4.5));width=.16
        for i,(key,label) in enumerate([('input_generation_ms','Generate'),('packing_ms','Pack'),('scatter_ms','Scatter'),('gather_ms','Gather'),('output_reordering_ms','Reorder')]):
            ax.bar(x+i*width,[f(r,key) for r in fixed],width=width,label=label)
        ax.set_xticks(x+.32,labels,rotation=25,ha='right');ax.set_ylabel('Median phase-max time (ms)');ax.legend(ncol=3)
        ax.set_title('Communication phase diagnostics, 8 allocated CPUs')
        save(fig,8,'communication_breakdown')
    else:
        pending(7,'compute_and_communication','No fixed-resource measurements.');pending(8,'communication_breakdown','No fixed-resource measurements.')
    cross=choose('pattern_crossover','adder')
    for number,name,speedup in [(9,'time_vs_patterns',False),(10,'performance_crossover',True)]:
        if not cross:
            pending(number,name,'No pattern crossover measurements.');continue
        fig,ax=plt.subplots(figsize=(8,4.5))
        baseline={r['pattern_count']:f(r,'total_ms') for r in cross if r['implementation']=='cpu-single'}
        for kind in ('cpu-single','pthread','mpi','hybrid'):
            group=sorted([r for r in cross if r['implementation']==kind],key=lambda r:int(r['pattern_count']))
            if not group:continue
            values=[baseline[r['pattern_count']]/f(r,'total_ms') if speedup else f(r,'total_ms') for r in group]
            ax.plot([int(r['pattern_count']) for r in group],values,'-o',label=kind+(' (1 CPU)' if kind=='cpu-single' else ' (8 CPUs)'))
        ax.set_xscale('log',base=2)
        if not speedup:ax.set_yscale('log')
        else:ax.axhline(1,color='grey',linestyle='--')
        ax.set_xlabel('Patterns (adder)');ax.set_ylabel('Speedup vs 1 CPU' if speedup else 'Median request time (ms)')
        ax.legend();ax.grid(alpha=.2);save(fig,number,name)
    hybrid=[r for r in fixed if r['implementation']!='pthread']

    def heatmap(number,name,rows,xkey,ykey,title):
        if not rows:return pending(number,name,'No measured heatmap configurations.')
        xs=sorted(set(r[xkey] for r in rows),key=lambda x:float(x) if str(x).replace('.','').isdigit() else str(x))
        ys=sorted(set(r[ykey] for r in rows),key=lambda x:float(x) if str(x).replace('.','').isdigit() else str(x))
        matrix=np.full((len(ys),len(xs)),np.nan)
        for r in rows:matrix[ys.index(r[ykey]),xs.index(r[xkey])]=f(r,'total_ms')
        fig,ax=plt.subplots(figsize=(7,4.5));image=ax.imshow(np.ma.masked_invalid(matrix),aspect='auto',cmap='viridis')
        for y in range(len(ys)):
            for x in range(len(xs)):
                if np.isfinite(matrix[y,x]):ax.text(x,y,f'{matrix[y,x]:.3f}',ha='center',va='center',color='white')
        ax.set_xticks(range(len(xs)),xs);ax.set_yticks(range(len(ys)),ys)
        ax.set_xlabel(xkey);ax.set_ylabel(ykey);ax.set_title(title);fig.colorbar(image,ax=ax,label='Median request time (ms)')
        save(fig,number,name)
    heatmap(11,'ranks_threads_heatmap',hybrid,'mpi_ranks','threads_per_rank','8 CPUs only; unmeasured cells are blank')
    schedule=choose('hierarchical_scheduling')
    representative=next((r for r in schedule if r['mpi_schedule']=='dynamic' and r['thread_schedule']=='dynamic'),None)
    rank_sample=[]
    if representative:
        rank_sample=[r for r in ranks if r['config_id']==representative['config_id'] and r['repeat_id']=='0']
    ranklabels=[f"rank {r['rank']}" for r in rank_sample]
    for number,name,key,label in [(12,'rank_workload','assigned_words','Assigned packed words'),(13,'rank_compute','compute_ms','Rank compute time (ms)'),(14,'rank_peak_rss','peak_rss_mib','Process-lifetime peak RSS (MiB)')]:
        bar(number,name,rank_sample,key,label,ranklabels,'Dynamic 4r x 2t; rank 0 dedicated master; repeat 0')
    bar(15,'aggregate_memory',fixed,'sum_rank_peak_rss_mib','Sum of process-lifetime rank peaks (MiB)',labels,'Not a simultaneous job-memory peak; shared pages may repeat')
    schedlabels=[r['mpi_schedule']+'/'+r['thread_schedule'] for r in schedule]
    bar(16,'scheduling',schedule,'total_ms','Median request time (ms)',schedlabels,'4r x 2t: static=8 compute workers; dynamic=6 + master')
    pending(17,'heterogeneous_nodes','No big/little/mixed cluster allocation; same-host ranks are not nodes.')
    chunks=sorted(choose('mpi_chunk'),key=lambda r:int(r['mpi_chunk']))
    bar(18,'dynamic_chunk_sensitivity',chunks,'total_ms','Median request time (ms)',[r['mpi_chunk'] for r in chunks],'MPI chunk size (tiles), 8 ranks, 7 compute workers + master')
    bar(19,'load_balance',schedule,'load_balance_efficiency','LBE (nonzero-work compute ranks)',schedlabels,'Compute-time balance; not an isolated scheduling speedup')
    bar(20,'mpi_wait',schedule,'wait_ms','Max-rank MPI wait API time (ms)',schedlabels,'Wait includes blocking for workers; not CPU idle profiling')
    heatmap(21,'hierarchical_scheduling',schedule,'mpi_schedule','thread_schedule','4r x 2t; dedicated master reduces compute workers')
    heatmap(22,'two_level_chunks',choose('two_level_chunks'),'mpi_chunk','thread_chunk','Dynamic 4r x 2t; median time (ms)')
    comm=choose('communication')
    bar(23,'communication_variants',comm,'total_ms','Median request time (ms)',[r['layout']+'\n'+r['input_distribution']+'\n'+r['communication_method'] for r in comm],'Same inputs/kernel; nonblocking waits immediately')
    pending(24,'communication_overlap','Double buffering/progress/overlap not implemented or measured.')
    ablation=choose('ablation')
    bar(25,'ablation',ablation,'total_ms','Median request time (ms)',[r['variant']+f"\n{r['total_workers']} CPUs" for r in ablation],'Resource-changing ablations are labelled; no single-factor speedup claim')
    with (dest/'figure_index.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['figure','status']);writer.writeheader();writer.writerows(index)
    print(f'Generated {len(index)} PNG/SVG figure pairs: {dest}')


if __name__=='__main__':
    main()

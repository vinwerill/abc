"""Aggregate independently verified comparison runs without changing raw data."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', nargs='+', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    inputs = [run / name for run in args.runs for name in ['summary.csv', 'status.csv']]
    sources = [Path(__file__), Path(__file__).resolve().parent.parent / 'scripts/run_bottleneck_study.sh']
    provenance = {'runs': [str(run) for run in args.runs],
                  'inputs_sha256': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                  'analysis_sources_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    (args.out / 'analysis_manifest.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    for source in sources:
        (args.out / source.name).write_bytes(source.read_bytes())
    rows = []
    statuses = []
    for run in args.runs:
        with (run / 'summary.csv').open() as stream:
            rows.extend(dict(row, source_run=run.name) for row in csv.DictReader(stream))
        with (run / 'status.csv').open() as stream:
            statuses.extend(dict(row, source_run=run.name) for row in csv.DictReader(stream))
    for name, records in [('all_summary.csv', rows), ('all_status.csv', statuses)]:
        with (args.out / name).open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    lines = ['# Bottleneck study: measured comparisons', '',
             'Derived from summary.csv; times are medians of measured repeats. '
             'Speedup uses ABC packed in the same run, circuit, pattern count and seed.', '',
             '| Run | Circuit | Patterns | Seed | Nodes | PI / PO | ABC ms | Best configuration | Best ms | Speedup |',
             '|---|---|---:|---:|---:|---:|---:|---|---:|---:|']
    keys = sorted(set((r['source_run'], r['dataset'], r['design_id'], r['patterns'], r['seed']) for r in rows))
    for key in keys:
        case = [r for r in rows if (r['source_run'], r['dataset'], r['design_id'], r['patterns'], r['seed']) == key]
        baseline = next(r for r in case if r['backend'] == 'abc-packed')
        best = min(case, key=lambda r: float(r['request_ms']))
        config = f"{best['backend']} {best['mpi_ranks']}x{best['threads_per_rank']} T{best['tile_words']} G{best['groups']}"
        lines.append(f"| {key[0]} | {key[1]}:{key[2]} | {key[3]} | {key[4]} | {best['node_count']} | "
                     f"{best['pi_count']} / {best['po_count']} | {float(baseline['request_ms']):.4f} | "
                     f"{config} | {float(best['request_ms']):.4f} | {float(best['speedup_vs_abc_packed']):.2f}x |")
    lines += ['', '## Coverage', '', f"Configurations: {len(rows)}; measured samples: {sum(int(r['samples']) for r in rows)}.",
              f"Non-PASS statuses: {sum(r['status'] != 'PASS' for r in statuses)}. See all_status.csv for all skipped/failed reasons.", '',
              '## Measurement limits', '',
              '- All measured outputs and graph metadata were fully compared against original ABC.',
              '- Request excludes parsing, input loading, verification and process startup. MPI request includes communication and waits.',
              '- MPI communication_ratio includes API waits/idle; it does not isolate network transfer.',
              '- VmHWM includes process setup and verification; sum of rank lifetime peaks is not simultaneous job peak.',
              '- WSL perf hardware cycles/cache events are unavailable; cache/bandwidth explanations remain hypotheses.',
              '- Eight exposed virtual cores do not establish physical topology, P/E core placement, or multi-node scaling.',
              '- Best-of-grid choices describe this search, not universal optimal parameters.', '']

    # A seed supplies a repeat median. Show the range across independent seeds,
    # not a confidence interval or a merged sample pool.
    for dataset, design, patterns in sorted(set((r['dataset'], r['design_id'], r['patterns']) for r in rows)):
        focus = [r for r in rows if r['dataset'] == dataset and r['design_id'] == design and r['patterns'] == patterns
                 and 'focus' in r['source_run'] and r['backend'] == 'current-pthread']
        if not focus:
            continue
        groups = sorted(set(r['groups'] for r in focus), key=int)
        for group in groups:
            data = [r for r in focus if r['groups'] == group]
            fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
            for threads in sorted(set(r['threads_per_rank'] for r in data), key=int):
                tiles = sorted(set(int(r['tile_words']) for r in data if r['threads_per_rank'] == threads))
                medians, lower, upper = [], [], []
                for tile in tiles:
                    values = [float(r['request_ms']) for r in data if r['threads_per_rank'] == threads and int(r['tile_words']) == tile]
                    median = statistics.median(values)
                    medians.append(median); lower.append(median-min(values)); upper.append(max(values)-median)
                axes[0].errorbar(tiles, medians, yerr=[lower, upper], marker='o', capsize=3, label=f'{threads} threads')
                if len(tiles) > 1:
                    axes[0].set_xscale('log', base=2)
            axes[0].set(xlabel='Tile size (64-bit words)', ylabel='Request median (ms)', title='Tile sensitivity')
            axes[0].legend()
            for tile in sorted(set(r['tile_words'] for r in data), key=int):
                subset = [r for r in data if r['tile_words'] == tile]
                threads = sorted(set(int(r['threads_per_rank']) for r in subset))
                values = [statistics.median(float(r['request_ms']) for r in subset if int(r['threads_per_rank']) == t) for t in threads]
                if 1 in threads:
                    axes[1].plot(threads, [values[threads.index(1)] / v for v in values], marker='o', label=f'Tile {tile}')
            axes[1].plot([1, 8], [1, 8], '--', color='gray', label='Ideal')
            axes[1].set(xlabel='Threads', ylabel='Speedup vs same backend, tile, G; 1 thread', title='Parallel scaling')
            axes[1].legend()
            for ax in axes:
                ax.grid(alpha=.2)
            fig.suptitle(f'{dataset}:{design} | {int(patterns):,} patterns | G{group}')
            fig.text(.01, .01, 'Error bars: min/max of seed medians; no hardware cache counters available.', fontsize=9)
            fig.tight_layout(rect=(0, .04, 1, .95))
            name = f'{dataset}-{design}-p{patterns}-g{group}'
            for extension in ['png', 'svg']:
                fig.savefig(args.out / f'{name}.{extension}', dpi=200)
            plt.close(fig)
            lines += [f'## {dataset}:{design}, {patterns} patterns, G{group}', '', f'![Tile and scaling]({name}.png)', '']
    router = [r for r in rows if r['design_id'] == 'router' and 'focus' in r['source_run']]
    if router:
        patterns = sorted(set(r['patterns'] for r in router), key=int)
        fig, axes = plt.subplots(1, len(patterns), figsize=(5 * len(patterns), 4.8), squeeze=False)
        for ax, pattern in zip(axes[0], patterns):
            case = [r for r in router if r['patterns'] == pattern]
            for backend, field, label in [('current-pthread', 'request_ms', 'CPU request'),
                                           ('mpi', 'request_ms', 'MPI request'), ('mpi', 'compute_ms', 'MPI compute only')]:
                subset = [r for r in case if r['backend'] == backend and r['tile_words'] == '8']
                counts = sorted(set(int(r['allocated_workers']) for r in subset))
                values = [statistics.median(float(r[field]) for r in subset if int(r['allocated_workers']) == count) for count in counts]
                lower = [v-min(float(r[field]) for r in subset if int(r['allocated_workers']) == count) for count, v in zip(counts, values)]
                upper = [max(float(r[field]) for r in subset if int(r['allocated_workers']) == count)-v for count, v in zip(counts, values)]
                ax.errorbar(counts, values, yerr=[lower, upper], marker='o', capsize=3, label=label)
            abc = statistics.median(float(r['request_ms']) for r in case if r['backend'] == 'abc-packed')
            ax.axhline(abc, linestyle='--', color='gray', label='ABC packed request')
            ax.set(title=f'{int(pattern):,} patterns', xlabel='Workers (CPU threads or MPI ranks)', ylabel='Time (ms)', yscale='log')
            ax.grid(alpha=.2); ax.legend(fontsize=8)
        fig.suptitle('EPFL router: computation vs parallel overhead | tile 8, G1')
        fig.text(.01, .01, 'Error bars: range across three seed medians. MPI API time includes waits/idle. Single-node WSL.', fontsize=9)
        fig.tight_layout(rect=(0, .04, 1, .94))
        for extension in ['png', 'svg']:
            fig.savefig(args.out / f'router-overhead.{extension}', dpi=200)
        plt.close(fig)
        lines += ['## Router computation and overhead', '', '![Router overhead](router-overhead.png)', '']
    (args.out / 'MEASURED.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'Aggregated {len(rows)} configurations into {args.out}')


if __name__ == '__main__':
    main()

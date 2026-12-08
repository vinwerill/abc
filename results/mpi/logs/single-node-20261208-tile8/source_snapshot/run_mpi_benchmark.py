"""Single-node controlled experiments. Run under WSL/Linux from this checkout."""
import argparse
import csv
import datetime
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def append_csv(path, rows):
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists() and path.stat().st_size
    with path.open('a', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        if not exists:
            writer.writeheader()
        writer.writerows(rows)


def ingest(records, directory, experiment, config_id):
    ranks, threads, memories, communication, correctness, hardware = [], [], [], [], [], []
    timing = []
    for record in records:
        common = {'run_id': record['run_id'], 'experiment': experiment,
                  'config_id': config_id, 'repeat_id': record['repeat_id']}
        row = {k: v for k, v in record.items() if k != 'rank_stats'}
        timing.append({**common, **row})
        for rank in record['rank_stats']:
            rank_data = {**common, **{k: v for k, v in rank.items() if k != 'thread_stats'}}
            rank_data['cpus'] = json.dumps(rank_data['cpus'])
            ranks.append(rank_data)
            memories.append({**common, **{k: rank[k] for k in (
                'rank', 'hostname', 'peak_rss_mib', 'current_rss_mib', 'pss_mib',
                'circuit_bytes', 'local_input_bytes', 'local_output_bytes',
                'thread_buffer_bytes', 'send_buffer_bytes', 'receive_buffer_bytes',
                'explicit_allocated_bytes')}})
            for thread in rank['thread_stats']:
                threads.append({**common, 'rank': rank['rank'], **thread})
            if record['repeat_id'] == 0:
                hardware.append({**common, **{k: rank[k] for k in ('rank', 'hostname', 'cpu_model')},
                                 'cpus': json.dumps(rank['cpus']), 'job_id': record['job_id'],
                                 'partition': record['partition'], 'node_count_allocated': record['node_count_allocated']})
        communication.append({**common, **{k: record[k] for k in (
            'broadcast_ms', 'initial_broadcast_ms', 'input_generation_ms', 'packing_ms',
            'scatter_ms', 'gather_ms', 'output_reordering_ms', 'wait_ms', 'scheduling_ms',
            'logical_payload_bytes', 'scheduler_payload_bytes', 'point_to_point_api_calls_rank0',
            'communication_ratio', 'communication_ratio_note', 'communication_method',
            'input_distribution', 'layout')}})
        correctness.append({**common, 'circuit': record['circuit'], 'pattern_count': record['pattern_count'],
                            'correctness': record['correctness'], 'output_hash': record['output_hash']})
    for filename, rows in [('timing', timing), ('rank_stats', ranks), ('thread_stats', threads),
                           ('memory', memories), ('communication', communication),
                           ('correctness', correctness), ('hardware', hardware)]:
        append_csv(directory / (filename+'.csv'), rows)


def available_cpus(limit):
    # One logical CPU per exposed virtual core before using SMT siblings.
    allowed = sorted(os.sched_getaffinity(0))
    rows = subprocess.check_output(['lscpu', '-p=CPU,CORE,SOCKET'], text=True)
    selected, seen = [], set()
    for line in rows.splitlines():
        if line.startswith('#'):
            continue
        cpu, core, socket = map(int, line.split(','))
        if cpu in allowed and (core, socket) not in seen:
            selected.append(cpu)
            seen.add((core, socket))
    return (selected+[cpu for cpu in allowed if cpu not in selected])[:limit]


def cases():
    jobs = []
    def add(experiment, circuit='multiplier', patterns=65536, kind='mpi', ranks=4, threads=2, **kwargs):
        jobs.append(dict(experiment=experiment, circuit=circuit, patterns=patterns,
                         kind=kind, ranks=ranks, threads=threads, **kwargs))
    for circuit in ('adder', 'bar', 'multiplier'):
        for kind, ranks, threads in [('cpu', 1, 1), ('cpu', 1, 8), ('mpi', 1, 1),
                                     ('mpi', 1, 8), ('mpi', 2, 4), ('mpi', 4, 2), ('mpi', 8, 1)]:
            add('fixed_resources', circuit, kind=kind, ranks=ranks, threads=threads)
    for circuit in ('adder', 'multiplier'):
        for ranks in (1, 2, 4, 8):
            add('strong_scaling_single_node', circuit, ranks=ranks, threads=1)
            add('weak_scaling_single_node', circuit, patterns=16384*ranks, ranks=ranks, threads=1)
    for patterns in (64, 256, 1024, 4096, 16384, 65536, 262144, 1048576):
        for kind, ranks, threads in [('cpu', 1, 1), ('cpu', 1, 8), ('mpi', 8, 1), ('mpi', 2, 4)]:
            add('pattern_crossover', 'adder', patterns, kind, ranks, threads)
    for schedule in ('static', 'hardware', 'weighted', 'dynamic', 'guided'):
        for thread_schedule in ('static', 'dynamic'):
            add('hierarchical_scheduling', mpi_schedule=schedule, thread_schedule=thread_schedule,
                weights='1,1,1,1' if schedule == 'hardware' else '')
    for chunk in (1, 2, 4, 8, 16, 32, 64, 128):
        add('mpi_chunk', ranks=8, threads=1, mpi_schedule='dynamic', mpi_chunk=chunk)
    for mpi_chunk in (1, 4, 16):
        for thread_chunk in (1, 2, 4):
            add('two_level_chunks', mpi_schedule='dynamic', mpi_chunk=mpi_chunk, thread_chunk=thread_chunk)
    for layout in ('rank-major', 'per-pi'):
        for communication in ('blocking', 'nonblocking'):
            add('communication', layout=layout, communication=communication)
    add('communication', input_distribution='distributed')
    for recycling in (0, 1):
        for reuse in (0, 1):
            add('reuse', buffer_recycling=recycling, metadata_reuse=reuse)
    for groups in (1, 2, 4, 8):
        add('groups', groups=groups)
    for tile in (8, 32, 64, 128):
        add('memory_tiling', tile_words=tile)
    for variant, extra in [
        ('full', {}), ('without_groups', {'groups': 1}), ('without_simd', {'simd': 'packed'}),
        ('without_tiling', {'tile_words': 1024}), ('without_buffer_recycling', {'buffer_recycling': 0}),
        ('without_pthread', {'threads': 1}), ('without_mpi', {'kind': 'cpu', 'ranks': 1, 'threads': 8})]:
        base = dict(experiment='ablation', circuit='multiplier', patterns=65536,
                    kind='mpi', ranks=4, threads=2, variant=variant)
        base.update(extra)
        jobs.append(base)
    # Scalar/packed/SIMD are compared at exactly one compute worker.
    for simd in ('scalar', 'packed', 'avx2'):
        add('cpu_baselines', 'adder', 4096, 'cpu', 1, 1, simd=simd)
    return jobs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id')
    parser.add_argument('--warmup', type=int, default=3)
    parser.add_argument('--repeat', type=int, default=10)
    parser.add_argument('--experiment', help='Run just one named experiment')
    parser.add_argument('--tile-words', type=int, default=64, help='Default tile size; explicit tiling experiments retain their own sizes')
    args = parser.parse_args()
    stamp = args.run_id or datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    raw = ROOT/'results/mpi/raw'/stamp
    logs = ROOT/'results/mpi/logs'/stamp
    raw.mkdir(parents=True, exist_ok=False)
    logs.mkdir(parents=True, exist_ok=False)
    cpus = available_cpus(8)
    if len(cpus) != 8:
        raise RuntimeError('This fixed-resource suite requires eight available logical CPUs; use CLI for smaller allocations.')
    git = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    source_hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in [ROOT/'src/mpi/mpi_main.cpp', ROOT/'include/mpi/cpu_backend.hpp',
                               ROOT/'benchmarks/run_mpi_benchmark.py']}
    jobs = cases()
    if args.experiment:
        selected = args.experiment.split(',')
        jobs = [job for job in jobs if job['experiment'] in selected]
    random.Random(42).shuffle(jobs)
    manifest = {'run_id': stamp, 'cpus': cpus, 'git_commit': git, 'source_sha256': source_hashes,
                'epfl_commit': subprocess.check_output(['git', '-C', 'benchmarks/epfl', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                'warmup': args.warmup, 'repeat': args.repeat, 'default_tile_words': args.tile_words, 'jobs': jobs,
                'resource_definition': '8 logical CPUs selected one per WSL-exposed virtual core; not a claim about physical P/E cores',
                'memory_note': 'OS process lifetime peak includes oracle, calibration and warmup; sum of peaks is not simultaneous job peak',
                'completed': []}
    manifest_path = logs/'manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2))
    for name, cmd in [('lscpu', ['lscpu']), ('memory_start', ['free', '-h']),
                      ('numa', ['numactl', '--hardware']), ('disk_start', ['df', '-h', '.']),
                      ('mpi_version', ['ompi_info', '--version'])]:
        result = subprocess.run(cmd, text=True, capture_output=True, cwd=ROOT)
        (logs/(name+'.log')).write_text(result.stdout+result.stderr)
    for index, job in enumerate(jobs):
        config_id = f'{index:03d}'
        config_run_id = f'{stamp}_{config_id}'
        destination = logs/(config_id+'.jsonl')
        binary = ROOT/'build/mpi'/('benchmark_cpu' if job['kind']=='cpu' else 'benchmark_mpi')
        cmd = ['taskset', '-c', ','.join(map(str, cpus))]
        if job['kind'] == 'mpi':
            cmd += ['mpirun', '--bind-to', 'none', '--nooversubscribe', '-np', str(job['ranks'])]
        cmd += [str(binary)]
        defaults = {'simd': 'avx2', 'groups': 4, 'tile_words': args.tile_words, 'mpi_schedule': 'static',
                    'mpi_chunk': 4, 'thread_schedule': 'dynamic', 'thread_chunk': 1,
                    'input_distribution': 'centralized', 'layout': 'rank-major',
                    'communication': 'blocking', 'buffer_recycling': 1, 'metadata_reuse': 1}
        defaults.update({k: v for k, v in job.items() if k not in ('experiment', 'kind', 'ranks', 'variant')})
        defaults['circuit'] = str(ROOT/'benchmarks/epfl/arithmetic'/(job['circuit']+'.aig'))
        defaults.update(warmup=args.warmup, repeat=args.repeat, seed=42, json=str(destination))
        for key, value in defaults.items():
            if value != '':
                cmd += ['--'+key.replace('_', '-'), str(value)]
        cmd += ['--verify']
        environ = {**os.environ, 'AIG_RUN_ID': config_run_id, 'AIG_GIT_COMMIT': git}
        start = time.monotonic()
        result = subprocess.run(cmd, cwd=ROOT, env=environ, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        launcher_wall = time.monotonic()-start
        (logs/(config_id+'.log')).write_text(result.stdout)
        records = [json.loads(line) for line in destination.read_text().splitlines()] if destination.exists() else []
        passed = result.returncode == 0 and len(records) == args.repeat and all(r['correctness']=='PASS' for r in records)
        # Every rank must use CPUs inside the declared resource mask, with no overlap.
        for record in records:
            used = [cpu for rank in record['rank_stats'] for cpu in rank['cpus']]
            if len(used) != len(set(used)) or not set(used).issubset(cpus):
                passed = False
        manifest['completed'].append({'config_id': config_id, 'job': job, 'command': cmd,
                                      'returncode': result.returncode, 'launcher_wall_s': launcher_wall,
                                      'verified': passed})
        manifest_path.write_text(json.dumps(manifest, indent=2))
        if not passed:
            raise RuntimeError(f'Failed config {index}: {result.stdout} (see {destination})')
        ingest(records, raw, job['experiment'], config_id)
        with (logs/'EXPERIMENT_LOG.md').open('a') as doc:
            import statistics
            doc.write(f"\n### {config_run_id} — {job['experiment']}\n\n"
                      f"設定：`{json.dumps(job)}`\n\n"
                      f"Correctness：PASS；{args.warmup} warmups／{args.repeat} repeats；"
                      f"Total median：{statistics.median(r['total_ms'] for r in records):.6f} ms；"
                      f"Max-rank process-lifetime Peak RSS：{max(r['peak_rank_rss_mib'] for r in records):.3f} MiB。\n")
        print(f'{index+1}/{len(jobs)} {job["experiment"]} {job["circuit"]} '
              f'{job["kind"]} {job["ranks"]}x{job["threads"]} patterns={job["patterns"]} PASS '
              f'launcher={launcher_wall:.2f}s', flush=True)
    print('RUN_ID='+stamp, flush=True)


if __name__ == '__main__':
    main()

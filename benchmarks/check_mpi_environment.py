"""Reproducible WSL/Linux preflight. No performance claims from smoke timings."""
import datetime
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
STAMP = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
OUT = ROOT / 'results' / 'mpi' / 'preflight' / STAMP
OUT.mkdir(parents=True, exist_ok=False)
checks = []


def run(name, command, timeout=60):
    try:
        result = subprocess.run(command, cwd=ROOT, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=timeout)
        code, output = result.returncode, result.stdout
    except (OSError, subprocess.TimeoutExpired) as error:
        code, output = -1, str(error)
    (OUT / (name + '.log')).write_text(output, encoding='utf-8')
    checks.append({'check': name, 'command': command, 'exit_code': code,
                   'log': str(OUT / (name + '.log'))})
    print(f'{name}: exit={code}', flush=True)
    return code, output


tools = {name: shutil.which(name) for name in (
    'gcc', 'g++', 'make', 'cmake', 'mpicc', 'mpicxx', 'mpirun', 'python3',
    'git', 'numactl', 'taskset', 'perf', 'srun', 'sbatch', 'sinfo', 'sacct')}
run('cpu', ['lscpu'])
run('cpu_mapping', ['lscpu', '-e=CPU,NODE,SOCKET,CORE,ONLINE'])
run('numa', ['numactl', '--hardware'])
run('memory', ['free', '-h'])
run('disk', ['df', '-h', '.', '/tmp', '/'])
run('os', ['cat', '/etc/os-release'])
run('compiler', ['g++', '--version'])
run('mpi_compiler', ['mpicxx', '--showme:version'])
run('mpi_runtime', ['ompi_info', '--version'])
run('mpi_launcher_version', ['mpirun', '--version'])
run('cmake', ['cmake', '--version'])
run('git_commit', ['git', 'rev-parse', 'HEAD'])
run('epfl_commit', ['git', '-C', 'benchmarks/epfl', 'rev-parse', 'HEAD'])
run('perf_hardware', ['perf', 'stat', '-e', 'cycles,instructions', '--', 'true'])
run('plotting', ['python3', '-c',
    "import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as p; "
    "import numpy as np; "
    "p.plot(np.arange(3),np.arange(3)); "
    f"p.savefig({str(OUT / 'plot_probe.png')!r},dpi=200); "
    f"p.savefig({str(OUT / 'plot_probe.svg')!r}); "
    "print('numpy='+np.__version__+' matplotlib='+matplotlib.__version__)"])
run('memory_interfaces', ['python3', '-c',
    "from pathlib import Path; import resource; "
    "print('getrusage=',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss); "
    "print(Path('/proc/self/status').read_text()); "
    "print(Path('/proc/self/smaps_rollup').read_text())"])
binary = OUT / 'mpi_environment_probe'
code, _ = run('mpi_compile', ['mpicxx', '-std=c++17', '-O2', '-Wall', '-Wextra',
    '-pthread', 'benchmarks/mpi_environment_probe.cpp', '-o', str(binary)])
if code == 0:
    for ranks in (1, 2, 4):
        run(f'mpi_pthread_{ranks}_ranks', ['mpirun', '--bind-to', 'none',
            '--nooversubscribe', '-np', str(ranks), str(binary)])

memory = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
summary = {
    'timestamp_utc': STAMP, 'hostname': platform.node(), 'platform': platform.platform(),
    'tools': tools, 'allowed_logical_cpus': sorted(os.sched_getaffinity(0)),
    'memory_info': memory, 'workspace_free_bytes': shutil.disk_usage(ROOT).free,
    'slurm_environment': {k: v for k, v in os.environ.items() if k.startswith('SLURM_')},
    'epfl_aig_files': len(list((ROOT / 'benchmarks/epfl').rglob('*.aig'))),
    'checks': checks,
    'limitations': [
        'Single WSL host; no multi-node or heterogeneous cluster allocation supplied.',
        'WSL virtual topology must not be interpreted as physical P/E-core topology.',
        'Smoke elapsed times are not benchmark results or speedup measurements.',
        'No independent optimized CPU/pthread/GROUPS benchmark exists in this checkout.',
        'No hardware perf counters exposed for cycles/instructions.',
        'Workspace disk is almost full; pre-estimate memory and storage before large jobs.'
    ]
}
(OUT / 'environment.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print('REPORT=' + str(OUT), flush=True)

"""Independent fixture oracle, partition edge cases and distributed correctness."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
MASK = (1 << 64) - 1


def mix(x):
    x = (x + 0x9e3779b97f4a7c15) & MASK
    x = ((x ^ (x >> 30)) * 0xbf58476d1ce4e5b9) & MASK
    x = ((x ^ (x >> 27)) * 0x94d049bb133111eb) & MASK
    return x ^ (x >> 31)


def expected(patterns):
    words = (patterns + 63) // 64
    values = [[] for _ in range(7)]
    for w in range(words):
        a, b = [mix(42 ^ mix(p) ^ mix(w + 0x3141592653589793)) for p in range(2)]
        outs = [a & b, ~(~a & b) & MASK, ~(a & b) & MASK, 0, MASK, a, ~a & MASK]
        if w == words - 1 and patterns % 64:
            outs = [x & ((1 << (patterns % 64)) - 1) for x in outs]
        for p, x in enumerate(outs):
            values[p].append(x)
    result = 0
    for k, x in enumerate(x for row in values for x in row):
        result ^= mix(x ^ mix(k))
    return result


def fixture(path):
    # g3=a&b; g4=~a&b; g5=1&~g3; all output polarity/constant cases.
    outputs = [6, 9, 10, 0, 1, 2, 3]
    gates = [(4, 2), (4, 3), (7, 1)]
    data = bytearray(('aig 5 2 0 7 3\n' + ''.join(f'{x}\n' for x in outputs)).encode())
    for i, (hi, lo) in enumerate(gates, 3):
        for value in (2*i-hi, hi-lo):
            while value >= 128:
                data.append((value & 127) | 128)
                value >>= 7
            data.append(value)
    path.write_bytes(data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    circuit = out / 'edge_cases.aig'
    fixture(circuit)
    cases = []
    for patterns in (1, 63, 64, 65, 129, 1089):
        for schedule in ('static', 'weighted', 'hardware', 'dynamic', 'guided'):
            cases.append((4, 1, patterns, schedule, 'centralized', 'rank-major', 'avx2', 4, 3, 'dynamic', 'blocking', 1))
    for simd, groups in [('scalar', 1), ('packed', 1), ('avx2', 1), ('avx2', 2), ('avx2', 4), ('avx2', 8)]:
        cases.append((2, 2, 1089, 'static', 'centralized', 'per-pi', simd, groups, 17, 'static', 'blocking', 0))
    for schedule in ('static', 'weighted', 'dynamic', 'guided'):
        cases.append((2, 2, 1089, schedule, 'distributed', 'rank-major', 'avx2', 4, 17, 'dynamic', 'blocking', 1))
    for layout in ('per-pi', 'rank-major'):
        cases.append((4, 1, 65, 'static', 'centralized', layout, 'avx2', 4, 1, 'dynamic', 'nonblocking', 1))
    results = []
    for index, (ranks, threads, patterns, schedule, distribution, layout, simd, groups, tile, thread_schedule, communication, reuse) in enumerate(cases):
        destination = out / f'case_{index:03d}.jsonl'
        cmd = ['mpirun', '--bind-to', 'none', '--nooversubscribe', '-np', str(ranks),
               str(ROOT/'build/mpi/benchmark_mpi'), '--circuit', str(circuit),
               '--patterns', str(patterns), '--threads', str(threads), '--mpi-schedule', schedule,
               '--input-distribution', distribution, '--layout', layout, '--simd', simd,
               '--groups', str(groups), '--tile-words', str(tile), '--thread-schedule', thread_schedule,
               '--communication', communication, '--buffer-recycling', str(reuse),
               '--metadata-reuse', str(reuse), '--weights', '1,2,3,4',
               '--warmup', '0', '--repeat', '2', '--verify', '--json', str(destination)]
        if schedule == 'hardware':
            cmd[cmd.index('--weights')+1] = ','.join(str(i+1) for i in range(ranks))
        start = time.monotonic()
        result = subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=60)
        (out/f'case_{index:03d}.log').write_text(result.stdout)
        records = [json.loads(line) for line in destination.read_text().splitlines()] if destination.exists() else []
        ok = result.returncode == 0 and len(records) == 2 and all(
            row['correctness'] == 'PASS' and row['output_hash'] == expected(patterns) for row in records)
        results.append({'case': index, 'patterns': patterns, 'ranks': ranks, 'threads': threads,
                        'schedule': schedule, 'distribution': distribution, 'layout': layout,
                        'simd': simd, 'groups': groups, 'tile_words': tile, 'reuse': reuse,
                        'independent_python_oracle': 'PASS' if ok else 'FAIL',
                        'seconds': time.monotonic()-start, 'command': cmd})
        (out/'correctness.json').write_text(json.dumps(results, indent=2))
        print(f'correctness {index+1}/{len(cases)}: {"PASS" if ok else "FAIL"}', flush=True)
        if not ok:
            raise RuntimeError(result.stdout or f'Output/hash mismatch in case {index}')
    # CPU-only binary must produce the same independent-oracle hash too.
    result = subprocess.run([str(ROOT/'build/mpi/benchmark_cpu'), '--circuit', str(circuit),
        '--patterns', '1089', '--simd', 'avx2', '--threads', '4', '--warmup', '0',
        '--repeat', '1', '--verify'], cwd=ROOT, text=True, capture_output=True, timeout=60)
    if result.returncode or json.loads(result.stdout)['output_hash'] != expected(1089):
        raise RuntimeError('CPU-only oracle mismatch: '+result.stderr)
    print('CPU-only independent oracle: PASS', flush=True)


if __name__ == '__main__':
    main()

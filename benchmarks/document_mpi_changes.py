"""Reconstruct implementation diffs from archived experiment sources, not guesses.

Only three files were snapshotted during each measured batch. Diffs for other
new files describe their current addition relative to HEAD, not an exact date.
This tool never rewrites benchmark raw CSV/JSONL or their source snapshots.
"""
import csv
import datetime
import difflib
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
V1 = 'single-node-20261208-v1'
V2 = 'single-node-20261208-tile8'
SOURCES = ('include/mpi/cpu_backend.hpp', 'src/mpi/mpi_main.cpp',
           'benchmarks/run_mpi_benchmark.py')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(batch, source):
    return ROOT/'results/mpi/logs'/batch/'source_snapshot'/Path(source).name


def diff(old, new, before, after):
    return ''.join(difflib.unified_diff(old.splitlines(keepends=True),
        new.splitlines(keepends=True), fromfile=before, tofile=after))


def main():
    destination = ROOT/'results/mpi/changes'
    destination.mkdir(parents=True, exist_ok=True)
    reference = json.loads((ROOT/'results/mpi/logs'/V1/'manifest.json').read_text())['git_commit']
    tracked = set(subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', reference],
                                          cwd=ROOT, text=True).splitlines())
    phases = {'initial_cpu_mpi.patch': '', 'tile8_followup.patch': '',
              'post_measurement_fixes.patch': ''}
    verification = []
    for source in SOURCES:
        old = snapshot(V1, source).read_bytes()
        followup = snapshot(V2, source).read_bytes()
        current = (ROOT/source).read_bytes()
        for batch, data in ((V1, old), (V2, followup)):
            manifest = json.loads((ROOT/'results/mpi/logs'/batch/'manifest.json').read_text())
            assert digest(data) == manifest['source_sha256'][source], (batch, source)
        # These three paths did not exist in the original checkout.
        assert source not in tracked, 'Revisit initial diff if the changes have been committed'
        phases['initial_cpu_mpi.patch'] += diff('', old.decode(), '/dev/null', 'b/'+source)
        phases['tile8_followup.patch'] += diff(old.decode(), followup.decode(), 'v1/'+source, 'tile8/'+source)
        phases['post_measurement_fixes.patch'] += diff(followup.decode(), current.decode(), 'tile8/'+source, 'current/'+source)
        verification.append({'path': source, 'v1_sha256': digest(old),
                             'tile8_sha256': digest(followup), 'current_sha256': digest(current),
                             'v1_equals_tile8': old == followup})
    for name, content in phases.items():
        (destination/name).write_text(content, encoding='utf-8')
    tracked_changes = subprocess.check_output(['git','diff','--no-ext-diff',reference,'--',
                                               '.gitignore','depends.sh'],cwd=ROOT,text=True)
    (destination/'existing_tracked_changes.patch').write_text(tracked_changes,encoding='utf-8')

    # Inventory includes auxiliary code/scripts/docs, with no invented snapshots.
    paths = set()
    for pattern in ('include/mpi/*', 'src/mpi/*', 'benchmarks/*.py', 'benchmarks/*.cpp',
                    'scripts/*mpi*', 'docs/MPI_*.md'):
        paths.update(path for path in ROOT.glob(pattern) if path.is_file())
    paths.update(ROOT/path for path in ('.gitignore', 'depends.sh', 'docs/CPU_OPTIMIZATION.md',
                                      'docs/BENCHMARK_REPORT.md', 'docs/REPRODUCIBILITY.md'))
    inventory = []
    auxiliary = ''
    for path in sorted(paths):
        relative = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding='utf-8')
        inventory.append({'path': relative,
                          'change_vs_original_HEAD': 'existing file' if relative in tracked else 'new file',
                          'measured_batch_snapshots_available': relative in SOURCES,
                          'current_sha256': digest(path.read_bytes())})
        if relative not in tracked and relative not in SOURCES:
            auxiliary += diff('', text, '/dev/null', 'b/'+relative)
    (destination/'auxiliary_additions.patch').write_text(auxiliary, encoding='utf-8')
    with (destination/'file_inventory.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(inventory[0]))
        writer.writeheader(); writer.writerows(inventory)
    manifest = {'generated_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                'reference_git_commit': reference,
                'snapshot_verification': verification,
                'artifacts': {name: digest((destination/name).read_bytes()) for name in
                              (*phases,'auxiliary_additions.patch','existing_tracked_changes.patch','file_inventory.csv')},
                'scope_note': 'Three recorded source files have exact v1/tile8 snapshots. Auxiliary files have current-addition diffs only; no exact intermediate revision is claimed. Raw benchmark results are unchanged.'}
    (destination/'change_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('Verified archived hashes; wrote initial/follow-up/post-measurement diffs and file inventory.')
    for row in verification:
        print(row['path'], 'v1 == tile8:', row['v1_equals_tile8'])


if __name__ == '__main__':
    main()

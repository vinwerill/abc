"""Final artifact audit; does not rerun performance benchmarks."""
import csv
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for batch, expected in [('single-node-20261208-v1',1230),('single-node-20261208-tile8',820)]:
    raw=ROOT/'results/mpi/raw'/batch
    with (raw/'timing.csv').open() as stream: rows=list(csv.DictReader(stream))
    assert len(rows)==expected and all(row['correctness']=='PASS' for row in rows)
    manifest=json.loads((ROOT/'results/mpi/logs'/batch/'manifest.json').read_text())
    assert all(row['verified'] for row in manifest['completed'])
    for source,digest in manifest['source_sha256'].items():
        archived=ROOT/'results/mpi/logs'/batch/'source_snapshot'/Path(source).name
        assert hashlib.sha256(archived.read_bytes()).hexdigest()==digest,(batch,source)
    for filename in ('memory','rank_stats','thread_stats','communication','correctness','hardware'):
        assert (raw/(filename+'.csv')).stat().st_size>0
    figures=ROOT/'results/mpi/figures'/batch
    assert len(list(figures.glob('*.png')))==25 and len(list(figures.glob('*.svg')))==25
    print(batch,expected,'measured samples, raw datasets, archived source hashes, figures: PASS')
# Input identity must hold across rank/layout/kernel versions, independently of timing.
hashes={}
for path in (ROOT/'results/mpi/raw').glob('single-node-20261208-*/timing.csv'):
    with path.open() as stream:
        for row in csv.DictReader(stream):
            key=(row['circuit'],row['pattern_count'],row['seed'])
            hashes.setdefault(key,set()).add(row['output_hash'])
assert all(len(values)==1 for values in hashes.values()),'Cross-configuration output mismatch'
print('Cross-configuration and cross-batch output identities: PASS')

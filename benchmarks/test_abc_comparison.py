"""Differential correctness and CLI regression tests for the comparison tool."""
import csv
import argparse
import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from run_mpi_benchmark import ROOT
from test_mpi import fixture,expected


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cpu-policy',choices=['fixed','adaptive','autotune'],default='fixed')
    policy=parser.parse_args().cpu_policy
    stamp='test-abc-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+str(os.getpid())
    inputs=ROOT/'build/compare/tests'/stamp;inputs.mkdir(parents=True)
    circuit=inputs/'edge_cases.aig';fixture(circuit)
    command=[sys.executable,str(ROOT/'benchmarks/compare_with_abc.py'),'--no-build','--no-plots',
        '--circuit',str(circuit),'--patterns','1','63','64','65','129','1089',
        '--threads','2','--tile-words','3','17','--groups','1','4',
        '--include-original-scalar','--backends','current-scalar','current-packed','current-simd','current-pthread',
        '--mpi-config','2x1','--warmup','0','--repeat','1','--run-id',stamp]
    command+=['--cpu-policy',policy]
    result=subprocess.run(command,cwd=ROOT,text=True,capture_output=True,timeout=600)
    (inputs/'runner.log').write_text(result.stdout+result.stderr)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
    out=ROOT/'results/compare'/stamp
    with (out/'timing.csv').open() as stream:rows=list(csv.DictReader(stream))
    assert rows and all(r['correctness']=='PASS' and int(r['output_hash'])==expected(int(r['patterns'])) for r in rows)
    assert {'abc-packed','abc-scalar','current-scalar','current-packed','current-simd','current-pthread','mpi'}.issubset(r['backend'] for r in rows)
    print(f'{len(rows)} ABC differential configurations, independent Python formula, tails/tiles/groups/MPI: PASS',flush=True)

    case=out/'cases/d000-p65-s42'
    corrupted=inputs/'corrupted-reference.bin'
    payload=bytearray((case/'abc-reference.bin').read_bytes());payload[32]^=1;corrupted.write_bytes(payload)
    binary=ROOT/'build/compare/compare_worker'
    negative=[str(binary),'--engine','current','--circuit',str(circuit),'--patterns','65',
              '--input-file',str(case/'inputs.bin'),'--reference-file',str(corrupted),
              '--threads','1','--simd','packed','--warmup','0','--repeat','1']
    negative+=['--cpu-policy',policy]
    result=subprocess.run(negative,cwd=ROOT,text=True,capture_output=True,timeout=60)
    assert result.returncode!=0 and 'PO=0 pattern=0' in result.stderr
    (inputs/'corrupted-reference.log').write_text(result.stdout+result.stderr)
    print('Deliberately corrupted ABC reference rejected with PO/pattern location: PASS',flush=True)

    # The same full external reference must work for weighted/dynamic/guided,
    # including workers without tasks and recycling disabled.
    for schedule in ('weighted','dynamic','guided'):
        destination=inputs/(schedule+'.jsonl')
        args=['mpirun','--bind-to','none','--nooversubscribe','-np','4',str(ROOT/'build/mpi/benchmark_mpi'),
              '--circuit',str(circuit),'--patterns','65','--input-file',str(case/'inputs.bin'),
              '--reference-file',str(case/'abc-reference.bin'),'--mpi-schedule',schedule,'--threads','1',
              '--simd','avx2','--tile-words','3','--buffer-recycling','0','--warmup','0','--repeat','2',
              '--json',str(destination)]
        args+=['--cpu-policy',policy]
        result=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=60)
        (inputs/(schedule+'.log')).write_text(result.stdout+result.stderr)
        assert result.returncode==0,result.stdout+result.stderr
        records=[json.loads(line) for line in destination.read_text().splitlines()]
        assert len(records)==2 and all(r['correctness']=='PASS' and r['output_hash']==expected(65) for r in records)
        print(f'External ABC reference + MPI {schedule}, zero work and recycling off: PASS',flush=True)
    malformed=inputs/'sequential-header.aig';malformed.write_bytes(b'aig 2 1 1 1 0\n2\n2\n')
    bad_run=stamp+'-sequential'
    result=subprocess.run([sys.executable,str(ROOT/'benchmarks/compare_with_abc.py'),'--no-build',
        '--circuit',str(malformed),'--patterns','65','--threads','1','--repeat','1','--warmup','0',
        '--run-id',bad_run,'--no-plots'],cwd=ROOT,text=True,capture_output=True,timeout=60)
    assert result.returncode!=0
    with (ROOT/'results/compare'/bad_run/'status.csv').open() as stream:failures=list(csv.DictReader(stream))
    assert any('sequential' in row['reason'] for row in failures)
    print('Sequential input rejected rather than silently cutting latches: PASS',flush=True)
    (inputs/'VALIDATION.json').write_text(json.dumps(dict(run_id=stamp,configs=len(rows),status='PASS'),indent=2))
    print('TEST_RESULTS='+str(inputs),flush=True)


if __name__=='__main__':main()

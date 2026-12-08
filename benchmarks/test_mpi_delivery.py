"""Regression checks for final telemetry/argument/resource validation changes."""
import json
from pathlib import Path
import subprocess
from run_mpi_benchmark import ROOT
from test_mpi import fixture, expected

out=ROOT/'results/mpi/validation/schema2'
out.mkdir(parents=True,exist_ok=True)
circuit=out/'edge_cases.aig'
fixture(circuit)
cases=[('static',65,'centralized','per-pi','nonblocking'),
       ('weighted',65,'distributed','rank-major','blocking'),
       ('dynamic',1089,'centralized','rank-major','blocking'),
       ('guided',1089,'distributed','rank-major','blocking')]
for i,(schedule,patterns,distribution,layout,communication) in enumerate(cases):
    cmd=['mpirun','--bind-to','none','--nooversubscribe','-np','4',str(ROOT/'build/mpi/benchmark_mpi'),
         '--circuit',str(circuit),'--patterns',str(patterns),'--threads','2','--tile-words','3',
         '--mpi-schedule',schedule,'--input-distribution',distribution,'--layout',layout,
         '--communication',communication,'--warmup','0','--repeat','1','--verify']
    result=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True,timeout=60)
    (out/f'{i}.log').write_text(result.stdout+result.stderr)
    assert result.returncode==0,result.stderr
    row=json.loads(result.stdout)
    assert row['telemetry_schema']==2 and row['output_hash']==expected(patterns)
    actual=sum(t['tiles']>0 for r in row['rank_stats'] for t in r['thread_stats'])
    assert row['active_compute_workers']==actual
    assert sum(r['assigned_patterns'] for r in row['rank_stats'])==patterns
    assert row['estimated_node_bytes_rank0_host']>0
    print(schedule,'schema2, full output oracle, actual workers, tail count: PASS')

base=[str(ROOT/'build/mpi/benchmark_mpi'),'--circuit',str(circuit),'--warmup','0','--repeat','1']
for label,extra in [('unsupported_combo',['--mpi-schedule','dynamic','--communication','nonblocking']),
                    ('oversized_memory',['--patterns',str(1<<34)])]:
    result=subprocess.run(['mpirun','--bind-to','none','-np','2',*base,*extra],cwd=ROOT,text=True,capture_output=True,timeout=60)
    (out/(label+'.log')).write_text(result.stdout+result.stderr)
    assert result.returncode!=0
    assert ('blocking rank-major' in result.stderr if label=='unsupported_combo' else '1200 MiB' in result.stderr)
    print(label,'rejected: PASS')

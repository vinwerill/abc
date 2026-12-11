"""Independent full-word external-I/O checks, without requiring libabc.a."""
import json
from pathlib import Path
import struct
import subprocess

from test_mpi import ROOT, fixture, mix, MASK


def matrix(magic, rows, patterns, values):
    words=(patterns+63)//64
    return magic+struct.pack('<QQQ',rows,patterns,words)+struct.pack('<'+'Q'*len(values),*values)


def main():
    out=ROOT/'build/mpi/file-io-test';out.mkdir(parents=True,exist_ok=True)
    circuit=out/'edge.aig';fixture(circuit)
    records=0;configs=0
    for patterns in [1,65,1089]:
        words=(patterns+63)//64
        # Deliberately differs from the CLI seed: regeneration would fail.
        inputs=[mix(12345+p*99+w) for p in range(2) for w in range(words)]
        values=[[] for _ in range(7)]
        for w in range(words):
            a,b=inputs[w],inputs[words+w]
            outputs=[a&b,~(~a&MASK & b)&MASK,~(a&b)&MASK,0,MASK,a,~a&MASK]
            for p,value in enumerate(outputs):
                if w==words-1 and patterns%64:value&=(1<<(patterns%64))-1
                values[p].append(value)
        input_file=out/f'input-{patterns}.bin';reference=out/f'reference-{patterns}.bin'
        input_file.write_bytes(matrix(b'AIGIN001',2,patterns,inputs))
        expected=matrix(b'AIGOUT01',7,patterns,[v for row in values for v in row]);reference.write_bytes(expected)
        for policy in ['fixed','adaptive','autotune']:
            for schedule in ['static','weighted','dynamic','guided']:
                for recycle in [0,1]:
                    name=f'p{patterns}-{policy}-{schedule}-r{recycle}'
                    output=out/(name+'.bin');metadata=out/(name+'.meta');telemetry=out/(name+'.jsonl')
                    # Binary appends JSONL. Each invocation gets a fresh log.
                    if telemetry.exists():telemetry.unlink()
                    command=['mpirun','--bind-to','none','--nooversubscribe','-np','3',str(ROOT/'build/mpi/benchmark_mpi'),
                             '--circuit',str(circuit),'--patterns',str(patterns),'--seed','42',
                             '--input-file',str(input_file),'--reference-file',str(reference),
                             '--output-file',str(output),'--metadata-file',str(metadata),
                             '--threads','2','--cpu-policy',policy,'--mpi-schedule',schedule,
                             '--tile-words','3','--mpi-chunk','2','--groups','1','--simd','avx2',
                             '--buffer-recycling',str(recycle),'--warmup','1','--repeat','2','--json',str(telemetry)]
                    result=subprocess.run(command,cwd=ROOT,text=True,capture_output=True,timeout=60)
                    (out/(name+'.log')).write_text(result.stdout+result.stderr)
                    assert result.returncode==0,result.stdout+result.stderr
                    assert output.read_bytes()==expected,name+' output mismatch'
                    graph=b'AIGMET01'+struct.pack('<QQQQ',13,2,7,3)
                    graph+=struct.pack('<'+'I'*18,1,2,6,9,10,0,1,2,3,3,2,4,4,3,4,5,1,7)
                    assert metadata.read_bytes()==graph,name+' graph mismatch'
                    rows=[json.loads(line) for line in telemetry.read_text().splitlines()]
                    assert len(rows)==2 and all(r['correctness']=='PASS' and r['telemetry_schema']==3 for r in rows)
                    assert all(r['input_source']=='external-file' and r['cpu_policy']==policy for r in rows)
                    assert all(sum(rank['assigned_patterns'] for rank in r['rank_stats'])==patterns for r in rows)
                    records+=len(rows);configs+=1
    print(f'{configs} MPI/hybrid configurations, {records} repeats: independent full output/metadata, policies, schedules, tails, recycling PASS',flush=True)
    # Failures must identify a global bit location and fail the MPI job.
    reference=out/'reference-65.bin';bad=bytearray(reference.read_bytes());bad[32]^=1
    corrupted=out/'corrupted.bin';corrupted.write_bytes(bad)
    command=['mpirun','--bind-to','none','-np','2',str(ROOT/'build/mpi/benchmark_mpi'),
             '--circuit',str(circuit),'--patterns','65','--input-file',str(out/'input-65.bin'),
             '--reference-file',str(corrupted),'--cpu-policy','adaptive','--warmup','0','--repeat','1']
    result=subprocess.run(command,cwd=ROOT,text=True,capture_output=True,timeout=60)
    assert result.returncode!=0 and 'PO=0 pattern=0' in result.stderr,result.stdout+result.stderr
    print('Corrupted external reference rejected with global PO/pattern: PASS',flush=True)


if __name__=='__main__':main()

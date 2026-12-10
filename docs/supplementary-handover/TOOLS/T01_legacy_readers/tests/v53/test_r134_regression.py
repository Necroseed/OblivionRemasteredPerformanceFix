"""Independent R134 bug regressions + positive producer-contract probes (offline only)."""
import importlib.util
import json
import os
import random
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
def load(name):
    path = ROOT / 'tools' / name
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

v53 = load('v53_analyze.py')
r109 = load('r109_analyze.py')


def blob(seq, kind, payload=b''):
    body = struct.pack('<4IQ', 0x33535056, 1, kind, len(payload), seq)
    body += payload.ljust(224,b'\0')
    return body+struct.pack('<II',zlib.crc32(body),0)


def create_session(directory, stats, windows=b''):
    directory.mkdir(parents=True, exist_ok=True)
    (directory/'metadata.json').write_text(json.dumps({'session_id':'CASE'}))
    (directory/'summary.json').write_text(json.dumps({'session_id':'CASE','captured':1,'stats':stats}))
    (directory/'windows.bin').write_bytes(windows)
    (directory/'detail.bin').write_bytes(b'')


def stats(values, state=0, metric=0):
    hist=[0]*32
    for n in values:
        hist[next(i for i,e in enumerate(v53.EDGES) if e is None or n<=e)] += 1
    return {'state':state,'metric':metric,'count':len(values),'sum_us':sum(values),
            'min_us':min(values),'max_us':max(values),'hist':hist}


def invalid(candidate):
    try:
        v53.validate_stat(candidate)
        raise AssertionError('An impossible histogram was accepted')
    except ValueError as exc:
        assert str(exc)=='STATS_INVARIANT',str(exc)


def main():
    checks=0
    with tempfile.TemporaryDirectory() as td:
        t=Path(td); csv=t/'r109.csv'
        h='# OblivionPerfFix-ticksplit v1, OblivionPerfFix 1.5.0, pid=7\n'
        j='J,100,3,10,0,10,12,3,0,7,3,0,0\n'
        i='I,100,1,TICK,5,5,0x100,Actor,3,4,2\n'
        i_rank2=i.replace(',1,TICK',',2,TICK')
        csv.write_text(h+j+i+i_rank2)
        report=r109.analyze(csv)
        assert report['pair']['calls']==3 and not report['top_instances']
        assert report['input_quality']['anomalies']['I_conflicting_instance_ranks']==1
        checks+=1
        # One real instance in two windows MUST remain aggregated as two windows.
        i_200=i.replace('I,100,1,','I,200,2,')
        j_200=j.replace('J,100,','J,200,')
        csv.write_text(h+j+i+j_200+i_200)
        report=r109.analyze(csv)
        assert report['pair']['windows']==2 and report['top_instances'][0]['calls']==6
        assert report['top_instances'][0]['windows_seen']==2
        checks+=1
        # Different group/function in same valid window MUST NOT be de-duped.
        i2='I,100,2,TICK,6,6,0x200,Actor,2,3,2\n'
        csv.write_text(h+j+i+i2)
        report=r109.analyze(csv)
        assert len(report['top_instances'])==2 and report['status']=='VALID_INPUT'
        checks+=1
        # Same rank with different identities is a conflict, not a valid reading.
        csv.write_text(h+j+i+i2.replace(',2,TICK',',1,TICK'))
        report=r109.analyze(csv)
        assert not report['top_instances'] and report['input_quality']['anomalies']['I_conflicting_rows']==1
        checks+=1
        csv.write_text(j+h+j)
        try:
            r109.analyze(csv)
            raise AssertionError('Unverified prefix was accepted by strict mode')
        except ValueError as exc:
            assert 'FORMAT_HEADER' in str(exc)
        report=r109.analyze(csv,tolerant=True)
        assert report['status']=='QUALIFIED_PARTIAL_INPUT'
        assert report['input_quality']['anomalies']['pre_header_rows']==1
        assert report['pair']['windows']==2
        checks+=1
        # A header followed by two independent sessions containing the same window time is legal.
        csv.write_text(h+j+h+j)
        assert r109.analyze(csv)['pair']['windows']==2
        checks+=1
        for jbad in [j.replace(',10,0,10,',',10,0,999,'),
                     j.replace(',10,0,10,',',10,0,0,'),
                     j.replace(',12,3,0,7,',',12,2,0,7,'),
                     j.replace(',12,3,0,7,',',12,4,0,7,'),
                     j.replace(',12,3,0,7,',',12,3,0,999,')]:
            csv.write_text(h+jbad)
            report=r109.analyze(csv)
            assert report['pair']['windows']==0
            assert report['input_quality']['anomalies']['J_invalid_rows']==1
            checks+=1
        # Real producer emits decimals to four places: tolerate <=0.0002ms differences.
        jrounded=j.replace(',10,0,10,',',10.0001,0.0001,10.0000,')
        csv.write_text(h+jrounded)
        assert r109.analyze(csv)['pair']['windows']==1
        checks+=1
        # Writer's 32 bucket boundaries with inclusive upper end.
        values=[0]+[x for e in v53.EDGES if e is not None for x in (e,e+1)]
        for n in values:
            v53.validate_stat(stats([n]))
            checks+=1
        # Nontrivial valid distributions satisfy both sum bounds and extrema.
        rnd=random.Random(134)
        for _ in range(250):
            x=[rnd.randint(0,30_000_000) for _ in range(rnd.randint(1,150))]
            v53.validate_stat(stats(x))
            checks+=1
        # Counterexample from Codex: endpoints fit, bucket population makes sum impossible.
        hist=[0]*32;hist[0]=50;hist[1]=49;hist[31]=1
        impossible={'state':0,'metric':0,'count':100,'sum_us':10000001,
                    'min_us':0,'max_us':10000001,'hist':hist}
        invalid(impossible)
        checks+=1
        # Carefully chosen nontrivial buckets, corrupted only on total.
        genuine=stats([0, 1001, 1002, 2_000_001, 10_000_001])
        v53.validate_stat(genuine)
        for badtotal in (genuine['sum_us']-1_000_000,genuine['sum_us']+10_000_000):
            invalid({**genuine,'sum_us':badtotal})
            checks+=1
        root=t/'v53';create_session(root,[stats([1000,2000])])
        assert len(v53.analyze(root)['state_stats'])==1
        checks+=1
        create_session(root,[stats([1000,2000]),stats([1000,2000])])
        try:
            v53.analyze(root)
            raise AssertionError('Duplicate state/metric accepted')
        except ValueError as exc:
            assert str(exc)=='STATS_DUPLICATE_IDENTITY'
        checks+=1
        create_session(root,[stats([1000,2000]),stats([2000,3000],metric=1)])
        assert len(v53.analyze(root)['state_stats'])==2
        checks+=1
        # Classify valid-CRC unknown future journal kinds rather than silently discarding.
        create_session(root,[stats([1000])],blob(1,99))
        assert 'UNKNOWN_WINDOW_KIND' in v53.analyze(root)['quality']
        checks+=1
        create_session(root,[stats([1000,2000])])
        reportpath=t/'report.json';reportpath.write_text('OLD_VALID_REPORT\n')
        with patch.object(v53.os,'fsync',side_effect=OSError('disk full')):
            try:
                v53.atomic_write(reportpath,'TRUNCATION_TEST_NEW')
                raise AssertionError('Expected write failure')
            except OSError:
                pass
        assert reportpath.read_text()=='OLD_VALID_REPORT\n'
        assert not list(t.glob('*.tmp'))
        checks+=1
        with patch.object(v53.os,'replace',side_effect=PermissionError('access denied')):
            try:
                v53.atomic_write(reportpath,'TRUNCATION_TEST_NEW')
                raise AssertionError('Expected replace failure')
            except PermissionError:
                pass
        assert reportpath.read_text()=='OLD_VALID_REPORT\n'
        assert not list(t.glob('*.tmp'))
        checks+=1
        v53.atomic_write(reportpath,'NEW_VALID_REPORT\n')
        assert reportpath.read_text()=='NEW_VALID_REPORT\n'
        checks+=1
        proc=subprocess.run([sys.executable,str(ROOT/'tools'/'v53_analyze.py'),str(root),
                             '--out',str(t/'missing'/'report.json')],capture_output=True,text=True)
        assert proc.returncode==3 and 'OUTPUT_FAILURE' in proc.stdout
        checks+=1
    print(f'PASS R134 independent fixes: {checks} test assertions/scenarios')

if __name__=='__main__':main()

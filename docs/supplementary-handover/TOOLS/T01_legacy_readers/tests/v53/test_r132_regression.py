"""R132 negative and positive regressions for the two offline-only analyzers."""
import importlib.util
import json
import math
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    path = ROOT / 'tools' / name
    spec = importlib.util.spec_from_file_location(name.removesuffix('.py'), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


v53 = load('v53_analyze.py')
r109 = load('r109_analyze.py')


def pack(seq, kind, payload):
    assert len(payload) <= 224
    raw = struct.pack('<4IQ', 0x33535056, 1, kind, len(payload), seq)
    raw += payload.ljust(224, b'\0')
    return raw + struct.pack('<II', zlib.crc32(raw), 0)


def stat(*, count=2, total=34000, minval=17000, maxval=17000,
         state=0, metric=0, hist=None):
    if hist is None:
        hist = [0] * 32
        hist[13] = count
    return {'state': state, 'metric': metric, 'count': count,
            'sum_us': total, 'min_us': minval, 'max_us': maxval, 'hist': hist}


def session(root, *, stats=None, windows=b'', details=b''):
    root.mkdir(parents=True, exist_ok=True)
    (root / 'metadata.json').write_text(json.dumps({'session_id': 'TEST'}), encoding='utf-8')
    (root / 'summary.json').write_text(json.dumps({'session_id': 'TEST', 'captured': 2,
                                                  'stats': stats if stats is not None else [stat()]}), encoding='utf-8')
    (root / 'windows.bin').write_bytes(windows)
    (root / 'detail.bin').write_bytes(details)


def expect_invalid(root, expected='STATS_INVARIANT'):
    try:
        v53.analyze(root)
        raise AssertionError('invalid statistics accepted')
    except ValueError as exc:
        assert str(exc) == expected, (str(exc), expected)


def main():
    checks = 0
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / 'v53'
        session(root)
        report = v53.analyze(root)
        assert report['state_stats'][0]['mean_us'] == 17000
        for q in ('median_bounds', 'p95_bounds', 'p99_bounds'):
            assert report['state_stats'][0][q] == {'lower_us': 16667, 'upper_us': 18000}
        checks += 1
        # A quantile fixture whose median and upper quantiles fall into different bins.
        distinct_hist = [0]*32
        distinct_hist[0], distinct_hist[3], distinct_hist[21] = 2, 8, 10
        session(root, stats=[stat(count=20, total=530000, minval=1000,
                                  maxval=50000, hist=distinct_hist)])
        r = v53.analyze(root)['state_stats'][0]
        assert r['median_bounds'] == {'lower_us':3000,'upper_us':4000}
        assert r['p95_bounds'] == {'lower_us':40000,'upper_us':50000}
        assert r['p99_bounds'] == {'lower_us':40000,'upper_us':50000}
        checks += 1
        for bad in [stat(count=0, total=0, minval=0, maxval=0, hist=[0]*32),
                    stat(count=-1), stat(hist=[-1] + [0]*31),
                    stat(state=99), stat(metric=-1), stat(metric=16),
                    stat(minval=18000, maxval=17000),
                    stat(count=2, total=0, minval=0, maxval=1, hist=[2]+[0]*31),
                    stat(count=2, total=199998, minval=1, maxval=2),
                    stat(hist=[2] + [0]*31)]:
            session(root, stats=[bad]);expect_invalid(root);checks += 1
        session(root)
        with (root / 'summary.json').open('w', encoding='utf-8') as f:
            f.write('{"session_id":"TEST","stats":[{"state":0,"metric":0,"count":2,"sum_us":NaN,"min_us":1,"max_us":2,"hist":[]}] }')
        expect_invalid(root, 'NONFINITE_JSON_NUMBER');checks += 1
        # Window invariants: time cannot go backwards; average must not exceed maximum.
        def window(first, last, count, total, low, high, hist=None):
            hist = hist if hist is not None else stat()['hist']
            return pack(1, 2, struct.pack('<6Q2I32I', first, last, count, total, low, high,
                                           0, 0, *hist))
        session(root, windows=window(100, 200, 2, 34000, 17000, 17000))
        assert v53.analyze(root)['worst_retained_windows'][0]['mean_us'] == 17000
        checks += 1
        for v in [window(200, 100, 2, 34000, 17000, 17000),
                  window(100, 200, 2, 199998, 1, 2),
                  window(100, 200, 2, 34000, 5, 5)]:
            session(root, windows=v)
            r = v53.analyze(root)
            assert 'WINDOW_INVARIANT' in r['quality'] and not r['worst_retained_windows']
            checks += 1
        # Exactly identical sequence should not double-count; different payload under same sequence is invalid.
        class_rec = pack(2, 3, struct.pack('<ddIII160s4x', 1000.0, 3.0, 0, 0, 3, b'Actor'))
        class_other = pack(2, 3, struct.pack('<ddIII160s4x', 1000.0, 5.0, 0, 0, 3, b'Actor'))
        session(root, windows=class_rec + class_rec)
        r = v53.analyze(root)
        assert r['class_ranking_retained_windows_only'][0]['calls'] == 3
        assert r['window_integrity']['duplicate_sequences'] == 1
        assert r['window_integrity']['sequence_gaps'] == 0
        checks += 1
        session(root, windows=class_rec + class_other)
        r = v53.analyze(root)
        assert not r['class_ranking_retained_windows_only']
        assert r['window_integrity']['conflicting_sequences'] == 1
        checks += 1
        session(root)
        out_target = Path(td) / 'missing_directory' / 'data.json'
        proc = subprocess.run([sys.executable, str(ROOT/'tools'/'v53_analyze.py'),
                               str(root), '--out', str(out_target)],
                              capture_output=True, text=True)
        assert proc.returncode == 3 and 'OUTPUT_FAILURE' in proc.stdout
        checks += 1
        session(root, stats=[stat(count=0, total=0, minval=0, maxval=0, hist=[0]*32)])
        proc = subprocess.run([sys.executable, str(ROOT/'tools'/'v53_analyze.py'), str(root)],
                              capture_output=True, text=True)
        assert proc.returncode == 2 and 'STATS_INVARIANT' in proc.stdout
        checks += 1

        # R109: valid row, duplicated entries and different function identities.
        prefix = '# OblivionPerfFix-ticksplit v1, OblivionPerfFix 1.5.0\n'
        j1 = 'J,100,3,10,0,10,12,3,0,7,3,1,0.5\n'
        i1 = 'I,100,1,TICK,5,5,0x100,Actor,3,4,2\n'
        i2 = 'I,100,2,TICK,6,6,0x200,Actor,1,2,1\n'
        p = Path(td) / 'r109.csv'
        p.write_text(prefix + j1 + i1 + i2, encoding='utf-8')
        result = r109.analyze(p)
        assert result['pair']['windows'] == 1 and result['pair']['calls'] == 3
        assert result['pair']['overflow_calls'] == 1 and result['pair']['overflow_ms'] == 0.5
        assert len(result['top_instances']) == 2
        assert result['status'] == 'VALID_INPUT'
        checks += 1
        # Repeated window timestamps in separate, explicitly delimited sessions are legitimate.
        p.write_text(prefix + j1 + i1 + prefix + j1 + i1, encoding='utf-8')
        multiple = r109.analyze(p)
        assert multiple['pair']['windows'] == 2 and multiple['pair']['calls'] == 6
        assert multiple['input_quality']['session_headers'] == 2
        assert len(multiple['top_instances']) == 2
        checks += 1
        p.write_text(prefix + j1 + j1 + i1 + i1, encoding='utf-8')
        result = r109.analyze(p)
        assert result['pair']['windows'] == 1 and result['pair']['calls'] == 3
        assert result['top_instances'][0]['calls'] == 3
        assert result['input_quality']['anomalies']['J_duplicate_rows'] == 1
        assert result['input_quality']['anomalies']['I_duplicate_rows'] == 1
        checks += 1
        p.write_text(prefix + 'J,100,3,bad,0,10,12,3,0,7,3,1,0.5\n'
                     + 'I,100,1,TICK,5,5,0x100,Actor,3,NaN,2\n'
                     + 'I,100,2,TICK,5,5,0x100,Actor,-5,2,2\n', encoding='utf-8')
        result = r109.analyze(p)
        assert result['pair']['windows'] == 0 and not result['top_instances']
        assert result['input_quality']['anomalies']['J_invalid_rows'] == 1
        assert result['input_quality']['anomalies']['I_invalid_rows'] == 2
        assert math.isfinite(result['pair']['wall_ms'])
        checks += 1
        p.write_text(j1, encoding='utf-8')
        try:
            r109.analyze(p)
            raise AssertionError('missing header accepted without qualification')
        except ValueError as e:
            assert 'FORMAT_HEADER' in str(e)
        assert r109.analyze(p, tolerant=True)['status'] == 'QUALIFIED_PARTIAL_INPUT'
        checks += 1
    print(f'PASS R132 regression tests: {checks} scenarios')


if __name__ == '__main__':
    main()

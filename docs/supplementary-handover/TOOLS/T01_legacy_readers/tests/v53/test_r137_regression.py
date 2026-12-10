"""R137 independent findings – exact producer-compatible R138 validation.

Only offline Python, no DLL, game, INI, or native hooks.
"""
import importlib.util
import itertools
import json
import struct
import tempfile
import zlib
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('v53_r138', ROOT / 'tools' / 'v53_analyze.py')
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


def stats(values):
    h = [0] * 32
    for x in values:
        h[v._bucket(x)] += 1
    return {
        'state': 0, 'metric': 0, 'count': len(values), 'sum_us': sum(values),
        'min_us': min(values), 'max_us': max(values), 'hist': h,
    }


def accepts(record):
    try:
        v.validate_stat(record)
    except ValueError as exc:
        assert str(exc) == 'STATS_INVARIANT', str(exc)
        return False
    return True


def journal_record(seq, kind, payload):
    assert len(payload) <= 224
    body = struct.pack('<4IQ', 0x33535056, 1, kind, len(payload), seq) + payload.ljust(224, b'\0')
    return body + struct.pack('<II', zlib.crc32(body), 0)


def make_session(directory, stat, window=None):
    directory.mkdir(exist_ok=True)
    (directory / 'metadata.json').write_text(json.dumps({'session_id': 'R138'}))
    (directory / 'summary.json').write_text(json.dumps({'session_id': 'R138', 'captured': 1, 'stats': [stat]}))
    (directory / 'windows.bin').write_bytes(window or b'')
    (directory / 'detail.bin').write_bytes(b'')


def main():
    checks = 0
    # Codex R137 got the *reason* right, but misstated the minimum:
    # 900+900+1001+1100 = 3901, not 4001.
    h = [0] * 32
    h[0], h[1] = 2, 2
    template = dict(state=0, metric=0, count=4, min_us=900, max_us=1100, hist=h)
    for n in (0, 3900, 4101):
        assert not accepts({**template, 'sum_us': n}), n
        checks += 1
    for n in (3901, 4000, 4001, 4100):
        assert accepts({**template, 'sum_us': n}), n
        checks += 1

    # Lowest legal 3901: [900,900,1001,1100]. Upper 4100:
    # [900,1000,1100,1100]. 4000 is also legal: [900,999,1001,1100].
    for values in ([900, 900, 1001, 1100], [900, 999, 1001, 1100],
                   [900, 1000, 1100, 1100]):
        assert accepts(stats(values))
        checks += 1

    unknown = v.MAX_U64
    assert not accepts(stats([unknown]))
    checks += 1
    assert accepts(stats([unknown-1]))
    checks += 1
    # A legal accumulated sum MAY equal UINT64_MAX.
    assert accepts(stats([1, unknown-1]))
    checks += 1
    assert accepts(stats([0, unknown-1]))
    checks += 1
    # Both endpoints can be in the last bucket without touching the sentinel.
    assert accepts(stats([10_000_001, unknown-10_000_001]))
    checks += 1

    # Shared summary+binary-window validation: invalid values must not enter
    # the list of worst windows, but must be explicitly qualified.
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)
        valid_summary = stats([900, 900, 1001, 1100])
        bad = struct.pack('<6Q2I32I', 1, 2, 4, 3900, 900, 1100, 0, 0, *h)
        make_session(path, valid_summary, journal_record(5, 2, bad))
        report = v.analyze(path)
        assert 'WINDOW_INVARIANT' in report['quality']
        assert not report['worst_retained_windows']
        checks += 1
        bad_sentinel = struct.pack('<6Q2I32I', 1, 2, 1, unknown, unknown, unknown,
                                   0, 0, *stats([unknown])['hist'])
        make_session(path, valid_summary, journal_record(6, 2, bad_sentinel))
        report = v.analyze(path)
        assert 'WINDOW_INVARIANT' in report['quality']
        checks += 1
        make_session(path, stats([unknown]))
        try:
            v.analyze(path)
            raise AssertionError('Unknown sentinel summary accepted')
        except ValueError as exc:
            assert str(exc) == 'STATS_INVARIANT', str(exc)
        checks += 1

    # Exhaustively check small REAL writer-compatible values around bucket
    # transitions; compare acceptance for each integer sum with exact reachable
    # values of every possible (count,min,max,hist) family. These domains are
    # contiguous, so every integer in the resulting span must be realizable.
    domains = [(998, 999, 1000, 1001, 1002),
               (1998, 1999, 2000, 2001, 2002),
               (0, 1, 2, 3, 4),
               (9_999_998, 9_999_999, 10_000_000, 10_000_001, 10_000_002)]
    tested_families = 0
    tested_sums = 0
    for domain in domains:
        families = defaultdict(set)
        for n in (1, 2, 3, 4):
            for samples in itertools.combinations_with_replacement(domain, n):
                s = stats(samples)
                assert accepts(s)
                checks += 1
                key = (s['count'], s['min_us'], s['max_us'], tuple(s['hist']))
                families[key].add(s['sum_us'])
        for (count, lo, hi, hist), sums in families.items():
            # Complete contiguous integer values between observed endpoints
            # are attainable under this restricted domain, because the domains
            # are whole integer ranges and each required extrema is reserved.
            assert set(range(min(sums), max(sums)+1)) == sums
            for total in range(max(0, min(sums)-1), max(sums)+2):
                actual = accepts(dict(state=0, metric=0, count=count, sum_us=total,
                                      min_us=lo, max_us=hi, hist=list(hist)))
                assert actual == (total in sums), (domain, count, lo, hi, total)
                tested_sums += 1
            tested_families += 1

    print(f'PASS R137 follow-up: {checks} direct positive/negative checks, '
          f'{tested_families} profile families, {tested_sums} candidate sums')


if __name__ == '__main__':
    main()

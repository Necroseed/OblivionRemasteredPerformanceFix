#!/usr/bin/env python3
"""Validate and summarize R109 J/I tick-split windows (I is censored top-24)."""
import argparse
import collections
import csv
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path

FORMAT = 'OblivionPerfFix-ticksplit v1'


def number(value):
    n = float(value)
    if not math.isfinite(n) or n < 0:
        raise ValueError('NONFINITE_OR_NEGATIVE')
    return n


def whole(value):
    # Do not silently convert floats, bools, noncanonical types, etc.
    n = int(value)
    if n < 0:
        raise ValueError('NEGATIVE_INTEGER')
    return n


def window_id(value):
    n = Decimal(value)
    if not n.is_finite() or n < 0:
        raise ValueError('BAD_WINDOW_ID')
    return n


def analyze(path, *, tolerant=False):
    source = Path(path)
    quality = collections.Counter()
    counts = collections.Counter()
    j_rows = {}
    i_rows = {}
    seen_header = False
    session_index = 0
    instance_ranks = collections.defaultdict(set)
    with source.open(encoding='utf-8-sig', newline='', errors='replace') as f:
        for row in csv.reader(f):
            if not row:
                continue
            if row[0].startswith('#'):
                if row[0] == '# ' + FORMAT:
                    seen_header = True
                    session_index += 1
                elif row[0].startswith('# OblivionPerfFix-ticksplit '):
                    raise ValueError('R109_UNSUPPORTED_FORMAT_VERSION')
                continue
            kind = row[0]
            if kind not in ('J', 'I'):
                # W, E, T, O, P, Q are legitimate unrelated producer rows.
                continue
            if not seen_header:
                if not tolerant:
                    raise ValueError('R109_FORMAT_HEADER_MISSING_OR_UNSUPPORTED')
                quality['pre_header_rows'] += 1
            counts[kind + '_seen'] += 1
            try:
                if kind == 'J':
                    if len(row) != 13:
                        raise ValueError('J_COLUMN_COUNT')
                    win = window_id(row[1])
                    parsed = {
                        'calls': whole(row[2]), 'wall_ms': number(row[3]),
                        'units_ms': number(row[4]), 'residual_ms': number(row[5]),
                        'gt_cycles': whole(row[6]), 'qtc_success': whole(row[7]),
                        'qtc_error': whole(row[8]), 'max_pair_residual_ms': number(row[9]),
                        'instance_entries': whole(row[10]), 'overflow_calls': whole(row[11]),
                        'overflow_ms': number(row[12]),
                    }
                    # Writer: residual is max(wall_us - units_us, 0), emitted as %.4f ms.
                    # Allow a conservative 0.0002 ms across decimal round trips.
                    eps = 0.0002
                    if abs(parsed['residual_ms'] - max(parsed['wall_ms'] - parsed['units_ms'], 0)) > eps:
                        raise ValueError('J_RESIDUAL_INVARIANT')
                    if parsed['max_pair_residual_ms'] > parsed['residual_ms'] + eps:
                        raise ValueError('J_MAX_RESIDUAL_INVARIANT')
                    if parsed['qtc_success'] + parsed['qtc_error'] != parsed['calls']:
                        raise ValueError('J_QTC_CALLS_INVARIANT')
                    key = (session_index, win)
                    target = j_rows
                else:
                    if len(row) != 11:
                        raise ValueError('I_COLUMN_COUNT')
                    win = window_id(row[1])
                    rank = whole(row[2])
                    if rank < 1 or rank > 24:
                        raise ValueError('I_RANK')
                    parsed = {
                        'session_tick_id': row[3], 'release_group': whole(row[4]),
                        'actual_group': whole(row[5]), 'fn_rva': row[6],
                        'component_class': row[7], 'calls': whole(row[8]),
                        'exclusive_ms': number(row[9]), 'max_exclusive_ms': number(row[10]),
                    }
                    if parsed['calls'] == 0 or parsed['max_exclusive_ms'] > parsed['exclusive_ms'] + 0.0001:
                        raise ValueError('I_AGGREGATE_INVARIANT')
                    key = (session_index, win, rank)
                    parsed['session_index'] = session_index
                    # The writer emits each unique instance once in the window;
                    # rank is only its position in the top-24 table, not identity.
                    ident = (session_index, win, parsed['session_tick_id'],
                             parsed['component_class'], parsed['release_group'],
                             parsed['actual_group'], parsed['fn_rva'])
                    instance_ranks[ident].add(rank)
                    target = i_rows
                if key in target:
                    if target[key] == parsed:
                        quality[kind + '_duplicate_rows'] += 1
                    else:
                        quality[kind + '_conflicting_rows'] += 1
                        # Invalidate both records under this identity; do not count arbitrary first.
                        target[key] = None
                else:
                    target[key] = parsed
            except (ValueError, OverflowError, InvalidOperation):
                quality[kind + '_invalid_rows'] += 1
    if not seen_header:
        if not tolerant:
            raise ValueError('R109_FORMAT_HEADER_MISSING_OR_UNSUPPORTED')
        quality['format_header_unverified'] += 1

    pair = {'windows': 0, 'calls': 0, 'wall_ms': 0.0, 'units_ms': 0.0,
            'residual_ms': 0.0, 'gt_cycles': 0, 'qtc_success': 0, 'qtc_error': 0,
            'overflow_calls': 0, 'overflow_ms': 0.0}
    for rec in j_rows.values():
        if rec is None:
            continue
        pair['windows'] += 1
        for k in pair:
            if k != 'windows':
                pair[k] += rec[k]
    bad_instances = {ident for ident, ranks in instance_ranks.items() if len(ranks) > 1}
    if bad_instances:
        quality['I_conflicting_instance_ranks'] += len(bad_instances)
    instances = collections.defaultdict(lambda: {
        'calls': 0, 'exclusive_ms': 0.0, 'max_exclusive_ms': 0.0, 'windows_seen': 0})
    observed_windows = collections.defaultdict(set)
    for (session, win, rank), rec in i_rows.items():
        if rec is None:
            continue
        identity = (session, win, rec['session_tick_id'], rec['component_class'],
                    rec['release_group'], rec['actual_group'], rec['fn_rva'])
        if identity in bad_instances:
            continue
        key = (rec['session_index'], rec['session_tick_id'], rec['component_class'], rec['release_group'],
               rec['actual_group'], rec['fn_rva'])
        v = instances[key]
        v['calls'] += rec['calls']
        v['exclusive_ms'] += rec['exclusive_ms']
        v['max_exclusive_ms'] = max(v['max_exclusive_ms'], rec['max_exclusive_ms'])
        observed_windows[key].add((session, win))
    for key, windows in observed_windows.items():
        instances[key]['windows_seen'] = len(windows)
    top = []
    for k, v in sorted(instances.items(), key=lambda kv: -kv[1]['exclusive_ms'])[:30]:
        top.append(dict(zip(('session_index', 'session_tick_id', 'component_class', 'release_group',
                             'actual_group', 'fn_rva'), k), **v))
    all_quality = dict(sorted(quality.items()))
    return {'schema': 'R109 J+I (partial top24 only)', 'source': str(path),
            'status': 'QUALIFIED_PARTIAL_INPUT' if all_quality else 'VALID_INPUT',
            'input_quality': {'format': FORMAT if seen_header else 'UNVERIFIED',
                              'session_headers': session_index,
                              'row_counts': dict(sorted(counts.items())),
                              'anomalies': all_quality},
            'pair': pair, 'top_instances': top,
            'caveats': ['J residual includes CPU work and waiting, not a measured pure wait',
                        'QueryThreadCycleTime values are cycles, not milliseconds',
                        'I contains top 24 per 2s only: no complete per-actor totals',
                        'I ID identifies tick function address only, not Skamp species',
                        'No actual Chaos substep counts or collision sweep callsites measured']}


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('csv_file', type=Path)
    cli.add_argument('--tolerant', action='store_true',
                     help='Read older files lacking the R109 format header, but report the missing verification.')
    args = cli.parse_args()
    try:
        output = analyze(args.csv_file, tolerant=args.tolerant)
        print(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False))
    except (ValueError, OSError, csv.Error) as exc:
        print(json.dumps({'status': 'INVALID_OR_INCOMPLETE_INPUT', 'error_code': str(exc)},
                         ensure_ascii=False, allow_nan=False))
        raise SystemExit(2)

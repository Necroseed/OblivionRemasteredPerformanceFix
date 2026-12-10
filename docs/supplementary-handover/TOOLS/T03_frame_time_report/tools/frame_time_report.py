#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Original upstream: Copyright (c) 2026 LTSharpe and contributors.
"""Optional offline statistics for a single PresentMon present-cadence stream.

Does not start capture, change files, infer foreground state, or certify coverage.
The legacy percentile index follows upstream BenchLib.cs; tail means are additional.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

QPC = 'CPUStartQPCTimeInMs'
DURATION = 'MsBetweenPresents'
IDENTITY = ('Application', 'ProcessID', 'SwapChainAddress')


def finite_number(value, name, *, positive=False):
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f'invalid {name}') from exc
    if not math.isfinite(v) or (v <= 0 if positive else v < 0):
        raise ValueError(f'invalid {name}')
    return v


def statistics_ms(durations):
    """Use exactly the supplied positive frame durations; never drop bad rows."""
    v = sorted(finite_number(x, 'frame duration', positive=True) for x in durations)
    if not v:
        raise ValueError('no eligible frames')
    n = len(v)

    def legacy_percentile(p):
        return v[min(n - 1, math.floor(n * p))]

    def tail_mean(denominator):
        k = (n + denominator - 1) // denominator
        # Scaling first avoids overflow of a sum of finite durations.
        mean = math.fsum(x / k for x in v[-k:])
        return k, mean

    def fps(ms):
        if ms <= 0:
            raise ValueError('duration too small to represent')
        value = 1000.0 / ms
        if not math.isfinite(value):
            raise ValueError('FPS outside representable range')
        return value

    k1, m1 = tail_mean(100)
    k01, m01 = tail_mean(1000)
    p99 = legacy_percentile(.99)
    p999 = legacy_percentile(.999)
    mean = math.fsum(x / n for x in v)
    return {
        'frame_count': n,
        'average_frame_time_ms': mean,
        'average_fps': fps(mean),
        'p99_frame_time_ms_legacy_index': p99,
        'p99_9_frame_time_ms_legacy_index': p999,
        'reciprocal_p99_fps_legacy_index': fps(p99),
        'reciprocal_p99_9_fps_legacy_index': fps(p999),
        'slowest_1pct_frame_count': k1,
        'slowest_1pct_mean_ms': m1,
        'slowest_1pct_mean_fps': fps(m1),
        'slowest_0_1pct_frame_count': k01,
        'slowest_0_1pct_mean_ms': m01,
        'slowest_0_1pct_mean_fps': fps(m01),
        'worst_frame_time_ms': v[-1],
    }


def analyze_csv(path, *, start_ms=None, end_ms=None, application=None,
                pid=None, swap_chain=None):
    """Read the upstream legacy CSV schema; reject ambiguous selected streams."""
    if (start_ms is None) != (end_ms is None):
        raise ValueError('supply both window bounds or neither')
    if start_ms is not None:
        start_ms = finite_number(start_ms, 'start bound')
        end_ms = finite_number(end_ms, 'end bound')
        if start_ms >= end_ms:
            raise ValueError('window start must precede end')
    requested = dict(zip(IDENTITY, (application, pid, swap_chain)))
    requested = {k: str(v).strip().casefold() for k, v in requested.items() if v is not None}
    if any(not v for v in requested.values()):
        raise ValueError('empty stream selector')
    times, durations = [], []
    stream = None
    outside = filtered = total = 0
    with Path(path).open('r', encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source, strict=True)
        cols = reader.fieldnames or []
        if len(set(cols)) != len(cols) or not {QPC, DURATION}.issubset(cols):
            raise ValueError('missing or duplicate CSV columns; expected legacy PresentMon QPC-ms/present-cadence schema')
        if not requested.keys() <= set(cols):
            raise ValueError('requested selector column absent')
        ids = [k for k in IDENTITY if k in cols]
        for row in reader:
            total += 1
            if None in row or any(v is None for v in row.values()):
                raise ValueError('malformed CSV record')
            if any(row[k].strip().casefold() != v for k, v in requested.items()):
                filtered += 1
                continue
            t = finite_number(row[QPC], QPC)
            if start_ms is not None and not start_ms <= t <= end_ms:
                outside += 1
                continue
            current = tuple(row[k].strip().casefold() for k in ids)
            if any(not v for v in current):
                raise ValueError('missing stream identity in selected row')
            if stream is None:
                stream = current
            elif stream != current:
                raise ValueError('multiple selected streams; provide exact selectors or separate the source')
            if times and t <= times[-1]:
                raise ValueError('duplicate or non-increasing selected QPC start')
            d = finite_number(row[DURATION], DURATION, positive=True)
            times.append(t)
            durations.append(d)
    result = statistics_ms(durations)
    result.update({
        'schema': 'present_cadence_tail_statistics_v1',
        'duration_column': DURATION,
        'timestamp_column': QPC,
        'window_inclusive_qpc_ms': [start_ms, end_ms] if start_ms is not None else None,
        'input_rows': total,
        'rows_excluded_by_stream_selector': filtered,
        'rows_outside_window': outside,
        'stream_identity_columns_checked': ids,
        'stream_identity_status': 'SINGLE_OBSERVED_IDENTITY' if len(ids) == len(IDENTITY) else 'IDENTITY_INCOMPLETE',
        'measurement_domain': 'PRESENT_CADENCE_ONLY',
        'capture_coverage': 'UNKNOWN',
        'foreground_state': 'UNKNOWN',
        'frame_generation': 'UNKNOWN',
        'process_generation': 'UNKNOWN',
        'causal_performance_gain': 'NOT_MEASURED',
    })
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv', type=Path)
    p.add_argument('--start-ms', type=float)
    p.add_argument('--end-ms', type=float)
    p.add_argument('--application')
    p.add_argument('--pid')
    p.add_argument('--swap-chain')
    a = p.parse_args(argv)
    try:
        report = analyze_csv(a.csv, start_ms=a.start_ms, end_ms=a.end_ms,
                             application=a.application, pid=a.pid, swap_chain=a.swap_chain)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (ValueError, OverflowError, csv.Error, OSError) as exc:
        # Do not echo a private input path, selector, or raw CSV contents.
        p.exit(2, f'frame_time_report: input rejected ({type(exc).__name__})\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())

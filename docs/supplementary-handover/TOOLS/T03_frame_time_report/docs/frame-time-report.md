# Optional offline frame-time report

`tools/frame_time_report.py` is an additive, standard-library Python 3.9+ reader for the legacy PresentMon CSV schema used by `FrameLog.Load` in `tools/BenchLib.cs`. It never launches a benchmark or modifies input files. It does not change `BenchLib.cs`, `Bench-Report.ps1`, existing benchmark definitions or reports.

```sh
python tools/frame_time_report.py fixtures/synthetic_present.csv
python -m unittest discover -s tests -p test_frame_time_report.py -v
```

The required columns are `CPUStartQPCTimeInMs` and `MsBetweenPresents`. Optional `--start-ms` and `--end-ms` limit the inclusive QPC-ms interval. Both are required if either is used. If identity columns are present, the selected rows must have one consistent observed identity. Optional `--application`, `--pid`, and `--swap-chain` select exact case-insensitive values; missing selector columns are rejected. Use separately selected capture files if these columns are missing or identities are ambiguous. A CSV with missing identity columns is reported as incomplete, not independently target-bound. Selected timestamps must strictly increase; selected durations must be finite and positive. Malformed records are rejected, not silently counted as valid. The reader does not duplicate all upstream CSV filtering choices; the legacy indices match on the same accepted input series.

## Metric definitions

Given n accepted durations in milliseconds sorted from shortest to longest, current upstream `BenchLib.cs` uses index `min(n-1, floor(n*p))` (zero-based) for a percentile. The reciprocal of the 99th or 99.9th percentile is an existing useful metric. This tool reports both under explicit names and adds:

- `slowest_1pct_mean_fps` = 1000 / mean of the largest ceil(n/100) durations.
- `slowest_0_1pct_mean_fps` = 1000 / mean of the largest ceil(n/1000) durations.

The average FPS is 1000 / mean duration. These metrics are not averages of per-frame instantaneous FPS. Counts and durations are returned alongside the reciprocals. A small input can yield a tail with only one sample; interpret the count, not the label alone.

For the supplied entirely synthetic fixture (990 durations of 16 ms, nine of 40 ms, one of 200 ms), the existing percentile index yields 40 ms at P99, or 25 FPS. The ten slowest durations average 56 ms, or 17.857142857 FPS. The single slowest frame is 200 ms, or 5 FPS. Neither number is a gameplay result.

## Limitations

This measures **present cadence**, not independently verified rendered/application FPS or display throughput. Frame generation, foreground state, capture continuity, process generation and causal improvement are unknown. Input timestamps and IDs cannot establish complete capture or independently attest process identity. The optional time window is selected by recorded starts, not a proof of complete-frame coverage. No automatic gap deletion, frame-generation divisor, A/B significance test, interpolation, or silent change to historical metrics. Python is optional and is not added as a dependency of the benchmark kit. No new game tests are required to run this standalone tool.

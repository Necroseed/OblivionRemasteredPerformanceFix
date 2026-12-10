# Benchmark: add optional slowest-frame 1% and 0.1% low statistics

## Motivation

The existing benchmark reports useful reciprocal-percentile low-FPS statistics. The reciprocal of the mean duration of the slowest fraction of frames answers a different question: how severe the slowest frames are on average. These values can differ substantially on a trace with a small number of long frames. Both definitions are useful, and historical benchmark results should remain comparable.

## Proposed change

Add an optional standalone Python reader for the legacy PresentMon CSV schema used by `FrameLog.Load`. It reports the existing `floor(n*p)` percentile convention with explicit names, and adds slowest-1%-mean and slowest-0.1%-mean metrics, their sample counts and corresponding frame times. It accepts a selected QPC-ms window and optional stream selectors, refuses malformed selected rows, ambiguous observed streams and non-increasing timestamps, and makes measurement limitations explicit.

No existing metric, benchmark output, default, C++ code, game behavior, CI workflow or benchmark-kit dependency is changed. The new reader is intentionally opt-in. On an identical accepted duration series, the two legacy index calculations match the current `BenchLib.cs` convention; this does not assert identical input-row filtering across the two readers.

## Reproduction and tests

Run `python -m unittest discover -s tests -p test_frame_time_report.py -v`. The 25 unittest methods exercise deterministic synthetic duration sequences, legacy index boundaries, tail counts, malformed inputs, stream selection, window boundaries and the CLI. The synthetic CSV can be generated without a game, external data or native capture. In the 1,000-frame example, the reciprocal P99 is 25 FPS and the slowest-1%-mean is approximately 17.86 FPS. These are illustrative synthetic values only.

## Scope and limitations

Present cadence is not a verified rendered-frame count. Coverage, frame generation, process generation and foreground state remain unknown. No gameplay improvement, runtime validation or new engine optimization is claimed. This is a draft for maintainer review; future integration into the existing C# report, if desired, can be a separate decision.

## Attribution

Original project and percentile convention: LTSharpe and contributors, MIT. The optional offline reader and tail-mean presentation are an independently prepared contribution based on the existing public metric definition and local analysis methodology. Preserve the upstream LICENSE and source-level notices. No game files, proprietary traces, other mods' code, personal data or executable payloads are included.

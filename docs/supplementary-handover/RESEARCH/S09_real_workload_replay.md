# Historical workload-grounded replay: exposure versus local speed

In the archived R244 offline comparison, the same accepted input sequence and record bytes from a historical gameplay capture were replayed against old and new implementations. The reported game-thread aggregate metrics were identical (75.4068 average, 30.3796 slowest-1%-mean and 8.9011 slowest-0.1%-mean FPS). These are game-thread period statistics, not PresentMon FPS and not an observed old-versus-new gameplay improvement.

The historical median times from nine paired alternating Linux-host trials per compiler were:

| Replay path | Observations | GCC old / new (ms) | Clang old / new (ms) |
|---|---:|---:|---:|
| Pacing full and 10-second maps | 113,575 accepted of 347,312 seen | 27.358 / 24.835 | 22.375 / 20.464 |
| Selected detail statistics | 62,874 frames, 943,110 valid values | 3.320 / 2.805 | 2.962 / 1.968 |
| Timeline CRC | 347,312 | 18.876 / 4.448 | 19.706 / 4.398 |
| Solver CRC | 65,536 | 16.605 / 2.968 | 16.320 / 3.440 |
| Journal CRC | 297,705 | 166.207 / 35.177 | 159.810 / 36.160 |

Combined CRC savings in the retained replay were about 159.1 and 151.8 ms respectively over the whole captured workload. Normalized by observed frames, these are approximately 0.00046 and 0.00044 ms per frame; this is a normalization of offline work, not a bound or measurement of saved game-thread time. Much of the work was monitor-side, and the selected-detail journal is not a full-session population. The replay excludes some final calculations and I/O; Windows scheduling, cache behavior and runtime overhead were not established.

Exposure was more informative than a large synthetic stress speedup. In 214 nonempty NPC statistics reports, 210 had a peak backlog of at most eight, and only four had larger peaks (10, 13, 14 and 18). These are interval maxima, not per-call distributions. Save-index instrumentation did not provide reliable per-save counts; three combined save microbenchmark cases were slower under both compilers. A local algorithmic improvement is not enough to claim a benefit on the critical path. The historical review therefore did not claim faster saves or a gameplay gain. No raw records, code, capture identifiers or executable payloads are included. No new replay or timing run was conducted for this handover.

# Gameplay bottlenecks observed across historical builds

This anonymized aggregate research summary is based on previously reviewed natural gameplay captures, not a controlled comparison with the public mod. No original logs, save files, timestamps identifying a player, PC identity, addresses or private repository references are included. The figures are historical observations from an experimental fork, not independently reproducible public benchmark results.

| Historical experimental build | Eligible interval domain and count | Average / slowest 1% mean / slowest 0.1% mean (FPS) | Important limitations |
|---|---|---|---|
| R396 | game-thread ticks, 696,813 pooled | 70.27 / 25.88 / 9.48 | Present capture unavailable; 97/97 recorded extreme events overlapped save activity |
| R400 | game-thread ticks, 182,821 pooled | 68.53 / 30.14 / 18.79 | Present coverage partial; six extreme events, all six overlapped saves; 8,536 moderate events |
| R402 | game-thread ticks, 14,784 | 47.21 / 28.07 / 21.50 | natural play, one session; no A/B; not directly comparable to previous load |
| R402 | eligible application-frame present intervals, 13,529 | 47.03 / 28.23 / 21.95 | capture partial; frame generation unknown |

Low FPS here is 1000 divided by mean interval duration in milliseconds for the slowest specified fraction, not the reciprocal of a percentile. The tick-domain numbers are not native rendered FPS. Do not pool these rows or infer deterioration/improvement across builds: gameplay load and observation domains differ.

In R402 the historical average game-thread period was 21.18 ms. Nested/overlapping Pair 3.676 ms (including replication wait 3.342 ms), TG3 2.915 ms (including residual 2.347 ms), and active command work describe different spans; they are not additive savings. A GPU-busy observation around 12.188 ms is a separate domain. Of four eligible frames above 50 ms, three were associated with long command phases and one with replication wait. Association is not proof of causal attribution or the identity of a producer. The save-overlap results suggest saving deserves investigation, but do not establish that save work is the sole cause or that shortening synchronization is safe.

The two R400 observations also showed different PhysicsController and movement exposure within the same revision. That is a reason to compare workload and ownership before judging a patch, not to infer performance from call counts alone. We do not request new capture sessions or propose bypassing waits, weakening cadence or changing save semantics. Useful focus areas for existing research are actual producer/consumer costs, end-physics work, save serialization and scene-dependent movement/physics activity. Existing upstream measurements may already resolve some questions.

# Technical handover: 18 optional review and porting topics

These topics are drawn from the closed experimental development line, not new fixes or submitted patches. Existing native and host qualification applies to the exact historical sources and fixtures only. No present upstream SelfTest, CI, public-scene A/B, engine lifetime, installation or merge readiness is asserted. Please consider only topics that add something to your current implementation; no additional benchmark or immediate implementation is requested. Any eventual code contribution would require rights clearance and a separate review against the current public source and normal contribution requirements.

| ID | Topic |
|---|---|
| C01 | Benchmark: add separately labelled slowest-frame mean metrics |
| C02 | Offline analysis: explicit frame domains and capture coverage |
| C03 | Offline diagnostics: clock-bound stack and task correlation |
| C04 | Diagnostics: preserve raw captures until verified archive publication |
| C05 | SaveRefIdIndex: bounded rebuild and first-occurrence preservation |
| C06 | Rig template reuse: bounded owner bookkeeping and indexed selection |
| C07 | Rig setup: exact ordered map lookup and reuse |
| C08 | RigTraceReuse: in-place local exact-match handling |
| C09 | Perception: dormant history and round-index review |
| C10 | Loose-file misses: avoid unnecessary exact-key allocation |
| C11 | Physics bulk insertion: stable radix and bounded scratch |
| C12 | Physics push: bounded reusable scratch and ordered jobs |
| C13 | GPU pool membership: exact bookkeeping only |
| C14 | Repath and overlap flow: exact key and ordered ledger |
| C15 | Topic sorting: exact comparison keys |
| C16 | Nav-link lookup: bounded tile cache |
| C17 | File I/O and CPU image resize: narrowly qualified components |
| C18 | Additional bounded native kernel research inventory |

## C01 — Benchmark: add separately labelled slowest-frame mean metrics

Preserve the current reciprocal-of-percentile metrics and add the reciprocal of the mean of the slowest ceil(1%) and ceil(0.1%) frame intervals, with the interval domain named. The two statistics answer different questions; neither is a replacement for the other. The historical offline analyzers and regression fixtures already implemented the tail-mean convention. Current upstream BenchLib.cs uses p99 and p99.9 reciprocals. A documentation patch is proposed separately. No new C# port or test is supplied. Synthetic-only examples and the historical reader are suitable starting points; do not copy private capture formats wholesale.

**Existing qualification**
Historical evidence: R173/R229/R232 and R402 gameplay review; prior CT3 comparison 08 Dec. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C02 — Offline analysis: explicit frame domains and capture coverage

Separate game-thread ticks, application starts, presents and display changes; preserve partial captures, exact clock identity and unknown frame-generation status. A successful file write is not complete capture coverage. Historical fixtures tested domain separation and discontinuities. Current upstream already has PresentMon and stack/time correlation; only missing coverage and identity checks are proposed for review. Existing private readers use project-specific schemas. No generic compatibility or full data integrity guarantee.

**Existing qualification**
Historical evidence: R229/R232; historical qualified offline reader; R402 runtime review. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C03 — Offline diagnostics: clock-bound stack and task correlation

Offer the design of exact-clock, identity-bound interval joins, explicit ambiguity and missing-coverage handling. The R394 review accepted the specific original and synthetic V1/V2/ETW joins; 20 existing offline checks were recorded in the prior contribution review. The same independent review found general malformed or incomplete inputs could retain misleading counts, and real observed native provenance remained open. Treat this as a narrow offline research/porting proposal, not a validated general analyzer. Do not include the native sampler, ETW supervisor, raw addresses or captured event bytes.

**Existing qualification**
Historical evidence: R394 independent delta report, OFFLINE_DIAG scoped GO / general inputs PARTIAL_BLOCKED / ETW_AUTO_RUN_NO_GO. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C04 — Diagnostics: preserve raw captures until verified archive publication

The historical central-session collector separated live data, archived data and completeness, verified part hashes and inventory before deletion, and retained uncertain or incomplete raw data. The R388 native qualification covered ten bounded archive cases with five published sets and explicit negative outcomes; the independent reviewer reconstructed 33 files from the five published sets. Actual game routing, power-loss guarantees and full live capture coverage were not established. The upstream collector already exists; offer only the verified-publication and loss-accounting design. No private paths, ACL details, observer binary or collector port.

**Existing qualification**
Historical evidence: R388 independent technical delta GO in scoped native fixtures; R384 security hold not overridden. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C05 — SaveRefIdIndex: bounded rebuild and first-occurrence preservation

The existing upstream SaveRefIdIndex already uses an index and rebuild behavior. The historical branch adds bounded rebuild/allocation and fast synchronization candidates while retaining first-occurrence behavior and fallback. R400 qualified a native fixture for RefID and save unwind; R401/R402 qualified related source, standalone and product-bound fixtures. This evidence does not establish full save roundtrip equivalence, real allocator ownership, or a gain in current upstream. Discuss an isolated save-index contribution only, not the disabled save-reader or broader save modification.

**Existing qualification**
Historical evidence: R248/R400/R401/R402; R402 refid group PASS. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C06 — Rig template reuse: bounded owner bookkeeping and indexed selection

Upstream already has RigImportTemplate, ownership tracking and bounded retained blocks. The historical branch investigated fixed-capacity template bookkeeping and exact-key bucket selection, and qualified the corresponding R401 native tests. Preserve template selection order, lifetime, listener checks and all existing fallback paths. No claim that a private fixture covers actual object ownership, visual equivalence or current upstream performance. A source comparison against the current upstream implementation should precede any contribution.

**Existing qualification**
Historical evidence: R400 rig native checks; R401 RigBucketIndex and ownership bookkeeping; scoped GO. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C07 — Rig setup: exact ordered map lookup and reuse

Existing upstream rig setup already caches work. A private ordered exact-match index and later rig map replay were technically qualified in R401/R402. The native R402 rig_map and rig_s1 groups and standalone rig_map_replay fixtures passed. Candidate value is lower lookup/allocation work while preserving exact key equality, first match and existing locks. Do not assume a hit is equivalent for new engine lifetimes or across changed upstream code. No new patch or visual/performance claim.

**Existing qualification**
Historical evidence: R400–R402 RigSetupIndex/RigMapReplay; R402 native rig_map and rig_s1 PASS. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C08 — RigTraceReuse: in-place local exact-match handling

Upstream already implements generation-scoped trace reuse. R402 technically qualified a later local trace implementation with standalone and product-bound native fixtures. Keep exact result equality, generation boundaries, nested-call behavior and verification counters. The two older R389 generation-mask alternatives were not promoted because screens were mixed or negative; do not transfer their evidence to this later candidate. The separate R389 unused-counter patch is the immediate minimal contribution. No actual game timing gain has been established for the in-place candidate.

**Existing qualification**
Historical evidence: R389 rejected mask variants; R402 rig_trace native/standalone PASS. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C09 — Perception: dormant history and round-index review

When an experimental cross-round feature was disabled, its history still incurred work in the older source. The isolated R390 opt-out had 15 positive/1 inconclusive model profiles, with warm/later-enable semantics retained in its tested scope. R401 RoundIndex had scoped native GO. Current upstream still has cross-round history, but source/configuration paths differ from the old patch; the final R402 profile kept LOS disabled. Do not submit a blind patch, infer live activation or reduce perception cadence. The standalone LOS job fixture only establishes its tested behavior.

**Existing qualification**
Historical evidence: R390 original; R401 RoundIndex GO; R402 los_off and standalone los_jobs PASS. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C10 — Loose-file misses: avoid unnecessary exact-key allocation

The historical branch investigated a transparent exact string-view lookup and failure handling for optional cache operations. R402 standalone and product-bound loose-file tests passed. Upstream already has LooseMissCache; a contribution should compare exact lookup, error semantics and lifetime with current implementation, not import all cache or menu changes. No game timing claim, and the separate menu-file cache remains excluded.

**Existing qualification**
Historical evidence: R402 loose_miss_host / loose native PASS; historical roadmap cache findings. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C11 — Physics bulk insertion: stable radix and bounded scratch

Historical R400 bulk-tree tests passed 3,088 full-state comparisons and 400 random flush scenarios in the native fixture. R402 qualified a later radix kernel and product-bound bulk group. Upstream already performs bulk insertion; proposed review concerns stable ordering and bounded temporary work only, with all reference outcomes and fallback preserved. The older optional bulk-scratch path was not qualified ON in R401. Actual engine allocator lifetime, live scene equivalence and net frame benefit are not proven. No synchronization bypass or physics-step reduction.

**Existing qualification**
Historical evidence: R259 Morton exploration; R400 P01 native; R402 bulk_radix and bulk PASS. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C12 — Physics push: bounded reusable scratch and ordered jobs

R400 recorded 34,041 ordered job traces in a controlled native fixture. R401 resolved its dense helper fixture gap with actual 256-job width-one and width-two executions and stock outcome parity. R402 standalone push jobs and product-bound push passed. The contribution concept is reuse of private scratch and equivalent job processing in the existing ordering. Actual engine callback, allocator, task-owner and fault contracts are separate. The old owner handoff and single-return candidates stayed OFF. No claim that a native mock gives real engine concurrency or FPS equivalence.

**Existing qualification**
Historical evidence: R400 native; R401 F-R401-01 CLOSED; R402 push group. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C13 — GPU pool membership: exact bookkeeping only

R401 qualified its private pool membership index within an exact source/profile and native fixture scope. The intended contribution is reduced membership lookup work while preserving original budget, pressure and retention behavior. Upstream already has pool retention and spare paths. The LoadPeak ON release-permission, fence, lifetime and handback contracts were not closed by the historical offline/mock correction. Do not include them, change residency or claim GPU memory savings.

**Existing qualification**
Historical evidence: R401 GpuPoolMembership GO_TECHNICAL; R393/R394 ON limitations; R400 pool matrix. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C14 — Repath and overlap flow: exact key and ordered ledger

Two separate historical optimization topics: exact repath key comparison and flow ledger membership. R401 qualified both; R402 product-bound repath passed. The R401 flow native group had 13 passing cases including bounded full-queue overflow and nested/abnormal paths. Existing upstream repath and flow mechanisms already exist. Review each topic separately, preserve ordering and full equality, and do not infer real engine route lifetime or actual NPC behavior from native doubles. No new source or benchmark.

**Existing qualification**
Historical evidence: R401 RepathKey/FlowLedger GO; R402 repath group. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C15 — Topic sorting: exact comparison keys

The private R402 topic-sort key kernel passed the standalone and product-bound native groups. Existing upstream topic_sort.cpp already sorts topics. A potentially isolated contribution should preserve ordering, ties, stable behavior, error cases and original lookup semantics; no claim that the currently qualified private implementation is needed upstream or improves startup on real game data. Do not include dialogue assets or captured game tables.

**Existing qualification**
Historical evidence: R402 topic_sort_host and topic native PASS. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C16 — Nav-link lookup: bounded tile cache

The private R402 nav cache kernel passed standalone and product-bound native checks. Existing upstream nav-link optimization remains the comparison target. Restrict review to exact cache identity, invalidation and fallback; preserve ownership and ordering. The fixture does not establish actual world/tile lifetime, pathfinding equivalence or net gameplay improvement on upstream 2.0.0. No new engine code or test.

**Existing qualification**
Historical evidence: R402 nav_cache_host and nav native PASS. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C17 — File I/O and CPU image resize: narrowly qualified components

Two independent review topics. Historical R400 file-read fixtures exercised real Windows temporary-file and pipe I/O with mocked engine state, with 19 passing checks for exact bytes and failure behavior. A separate HDR CPU fixture recorded 8,927,409 pixel comparisons; no mapped GPU texture readback was demonstrated. R402 product-bound I/O passed. The optional I/O completion batch was not qualified ON in R401. Preserve exact request/response semantics, failure fallback and visual equality; do not copy an entire reader or claim GPU behavior. Upstream already has both base mechanisms.

**Existing qualification**
Historical evidence: R400 r400_file_reads and HDR native; R402 io PASS; R401 IoCompletionBatch OFF. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

## C18 — Additional bounded native kernel research inventory

The R402 standalone suite and product-bound native tests also covered animation queue, destroy queue, cloth, body handling, Lumen ownership and water arithmetic. Preserve each as an individual review topic, with no inference that the game executed the exact path or that all ON/OFF combinations were qualified. Engine-facing lifetime, visual fidelity and ownership are not established by local kernels. The original source is held privately pending per-topic provenance, dependency and upstream-semantic review. These are not a combined performance PR.

**Existing qualification**
Historical evidence: R402 anim_queue/destroy_queue/water_fp/late/rest kernel standalone; destroy_off/on, anim, cloth, body, lumen, water native PASS. The exact original evidence remains private; only the stated scope is being offered. No new tests, public A/B, current upstream CI, installation or merge readiness claimed.

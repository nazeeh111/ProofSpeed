# Measurements and reproduction

The question is whether a different proof of the same statement is cheaper
to check. The unit is a **module**. A shorter source file, a smaller proof DAG
or a faster search is insufficient to accept a rewrite. The reported results
are observations on the named inputs and machines.

The [comparison index](results.md) includes timings and peak resident
memory, term sizes, source lengths, coverage, regressions and links to
the per-round data. The [GRH results](grh.md) distinguish compiler-generated
proofs from supplied terms. All timing percentages refer to their own
paired baselines.

## How to read a measurement

| Field or process | Scope |
| --- | --- |
| `compile` | Fresh Lean process compiling source into an object, including frontend work, kernel checks and writing output |
| `frontend.load_ns` | Import processing after parsing the header |
| `frontend.elaboration_ns` | Synchronous command processing including parsing, tactics and Lean's checks. One observation per source, with asynchronous elaboration disabled |
| `lean.read_ns`, `lean.import_ns` | Reading module parts and building a kernel environment from direct imports |
| `lean.kernel_ns` | Time inside the stock module replay, with diagnostics disabled |
| `lean.wall_ns` | Entire replay subprocess including startup and loading |
| `export` | Separate stock export process writing a rooted NDJSON closure to disk |
| `lean4lean` | Independent checker on the named module, with imports available |
| `nanoda`, `leanchecker` | Separate processes checking the exported closure, including reachable imported declarations |
| `peak_rss_bytes` | POSIX `wait4` maximum RSS per measured process, converted from KiB on Linux. Each peak belongs to one process |
| `value_nodes`, `theorem_nodes` | Sum of Lean expression object counts per value, or per theorem value. Sharing inside one value counts once |
| `kernel_allocations`, `unfolds` | Heartbeat-counter delta during module replay and unfold counts from separate instrumented theorem rechecks |
| `source` | UTF-8 bytes, physical lines, digest and combined emitted object-part bytes |

Each measurement of a checker starts a new process. Imports are already
built. The OS page cache, shared runner load, CPU frequency and disk cache
are uncontrolled. The harness alternates which side goes first. Checkpoint
hits never supply acceptance timings. The driver requests one Lean worker
for measured commands and one Nanoda thread. Search, diagnostics, staging,
profiling and consumer builds are outside the paired loop.

Compare medians of each side. Require more than 5% lower kernel time and
strictly fewer replay allocations. Reject a median wall-time increase larger
than the greater of 10% and 5 ms, or a peak RSS increase larger than the
greater of 5% and 1 MiB, for **any** replay, export or selected checker.
The release compiler also rejects an increase in **every pair** for any one
of these processes when all the increases exceed both 1% and the applicable
absolute floor of 5 ms or 1 MiB. A smaller or inconsistent increase within
the median limits can pass. It remains visible in the records. There is
no threshold on source length or on one-off frontend times.

We added the every-pair check after inspecting GRH. It can only veto a
previous approval. This policy determines what ships and provides no
independent statistical evidence. Original run decisions remain unchanged. In
particular, [readable fields](../results/geometry/grh-ext.json) and
[compact coordinates](../results/geometry/grh-compact-geometry.json) passed
the earlier median test. Nanoda was slower in all three pairs on each.
The compiler now retains the originals under these readings. Neither
standalone archive is included in the release. The separately measured
five-term combination passed both tests. Its export peak RSS rose by
1.84 MiB on a baseline of 7,352.81 MiB, about 0.025%.

The release driver requires at least three fresh pairs. The predefined small
project comparison uses five. This is a practical selection rule with small
samples, without a statistical significance or universal speedup claim.

## Raft and the calibration package

![Raft log continuity on Lean 4.36.0. Median kernel replay fell from 10.42 to 5.72 ms. Whole Lean replay fell from 144.23 to 138.72 ms.](replay.svg)

[Linux recheck](../results/recheck/) on GitHub-hosted Ubuntu 24.04, Lean
4.36.0. The units in this table are milliseconds and MiB. The corresponding
[Raft receipt](../results/recheck/proofspeed-raft.json) includes all five
samples per side and their order.

| Raft phase | Original ms | Rewrite ms | Original peak MiB | Rewrite peak MiB |
| --- | ---: | ---: | ---: | ---: |
| Kernel replay inside Lean | 10.42 | 5.72 | — | — |
| Full Lean replay process | 144.23 | 138.72 | 436.75 | 434.88 |
| Export | 489.14 | 402.56 | 730.33 | 728.13 |
| Lean4Lean | 329.38 | 328.44 | 420.66 | 420.22 |
| Nanoda | 153.56 | 62.47 | 24.18 | 24.18 |
| Lean from export | 369.54 | 173.32 | 122.59 | 116.54 |

The full Lean process includes kernel time. The exported closure and module
have different sizes. Adding these rows would double-count work.
[Two generated arithmetic proofs](../checked/Raft/proofspeed/change.diff)
use strict inequality directly. One other proof reduces to reflexivity.
The source grew from 115 to 117 lines before the attribution footer. The
theorem values fell from 2,388 to 1,732 nodes, diagnostic unfolds from
1,794 to 423, and replay allocations from 94,811 to 54,359.
The module comes from [Raft](../checked/Raft/UPSTREAM.txt). Only this one
self-contained file was ported to 4.36.0.

[Counts](../results/recheck/proofspeed-counts.json) is a synthetic positive
control. Median kernel time fell from 36.87 to 18.88 ms. Reusing an earlier
theorem and reversing its equality avoids two re-computations. On
[Batteries Fin](../results/recheck/proofspeed-fin.json) the trial changed
two declarations and replay went from 115.71 to 115.99 ms. It kept the
original. The [first run](../results/first-run/) also includes the initial
Batteries packaging failure. A subsequent fix restored sibling imports and
verified the staged package from source.

The [local macOS records](../results/macos/) capture earlier development
runs on a heavily loaded arm64 host. Counts fell back on export wall time
and then export RSS. The first run also had a packaging failure. Raft fell
back on whole Lean process time. No timing wins on macOS are inferred from
the single later correctness replay. Those records are normalized by
[record.py](../bench/record.py) from local journals, without a workflow SHA.

## Structurally held-out files

The [split](../bench/SPLIT.md) and [pins](../bench/cohort.json) distinguish
development from holdout. The [rule and cohort freeze](https://github.com/nazeeh111/ProofSpeed/commit/76e241ff4f0aebc7d33fc3edaa653eec53690bdd)
precedes the primary comparison. Projects and nonstandard import closures
are disjoint. All three selected files are included.

| Project | Compiler | Layout-only control | Same-model edit | tryAtEachStep with exact? |
| --- | --- | --- | --- | --- |
| [Cantor](../results/first-run/proofspeed-cantor.json) | No match at one site | Identical proofs | Contract rejected | One edit passed, kernel median 1.02 → 0.87 ms |
| [Landauer](../results/first-run/proofspeed-landauer.json) | No match at seven sites | Identical proofs | Two changed bodies, below gain threshold | Six edits, contract rejected |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | Four proposals, two retained in trial, three changed bodies, below gain threshold | Identical proofs | Compilation failed | 61 edits, contract rejected |

**Zero of three held-out modules shipped a rewrite.** Stepping Stones
replay went from 13.401 to 13.324 s. Its trial had 291,955 theorem nodes
against 292,460 originally. The development examples cannot be counted as
held-out improvements.

The layout control removes blank and full-line comment lines while retaining
indentation, then undergoes the same contract. It tests source compaction.
In GRH the compact edition is the author's alternate formalization. For the
[one-shot model control](../bench/refactors.json), the same coding model
that built the compiler supplied fixed proof terms after the freeze. The
author saw the inputs. This is a small, unblinded manual control without an
equal inference budget. [tryAtEachStep](https://github.com/dwrensha/tryAtEachStep)
is an external tactic refactoring tool. The harness runs `exact?`, selects
matching contiguous source ranges, filters overlaps and checks the resulting
batch. Rejection of a batch is not evidence that every suggestion fails.
The controls have their own fresh baseline, with the same process and
contract checks. No candidate checking metrics are invented after failure.

### Where the originals spent work

We recovered the [source locations and diagnostic counts](results.md#source-locations-in-the-original-trials)
from the original comparison artifacts. The source hash, complete decision
digest, declaration count, theorem count and total unfolds must match the
published trial. Ranking by per-theorem allocations keeps these diagnostic
checks separate from wall time.

In [Stepping Stones](https://github.com/idyllic47/stepping-stones-upper-bound-lean4/blob/565a19388949c3a22f3e039f1e433101ce2cecef/SteppingStones/Core.lean#L427-L429),
`geometry` uses `decide +kernel` to check finite lists of seed positions
and pairs of moves at two distances. The kernel reduces a generated helper
through the list tests and integer arithmetic. That helper accounted for
3,164,927 of 4,684,132 diagnostic unfolds (67.6%). The
[four proposed certificates](../results/source-costs/stones.json) were in
other declarations. None replaced this computation.

The helper for [Landauer's prefix count](https://github.com/mischa-thisness/physproof-system/blob/5d8c7ba274bd4877c326615eb013c3ac647444c2/silicon/PhysProofSoC/LandauerTile.lean#L57-L69)
comes from a theorem that uses `omega` in its induction step. The helper
accounted for 863 of 2,109 unfolds. In
[Cantor](https://github.com/keithadler/cantor-diagonal/blob/6657a93956b8a0acee1154bf5bd23728fc111c70/Cantor/Diagonal.lean#L23-L25)
the leading proof splits on a Boolean and invokes `decide`. It recorded
just 33 unfolds. The fraction of module work alone is a poor predictor of
the time that an edit might save.

To reproduce this extraction, run [the receipt reader](../.github/workflows/receipts.yml)
with `source_costs` enabled against a preserved compiler run. Use
`python3 bench/costs.py --collect READER_RUN_ID` to check and collect its
summaries. The [stored profiles](../results/source-costs/) remain available
after the intermediate Actions artifacts expire.

### External source compression

A second, separately recorded control uses the
[public GRH layout tools](https://github.com/user8485720/grh-golf-entry/tree/18efe4cdfb90f3a4d895aca766377f3c61f831dc/tools).
The [adapter](../bench/golf.py) removes comments, joins tactics, packs
commands and squeezes whitespace. It runs the tool's normalized parser
comparison under Lean 4.35.0, then compiles the result under each original
4.36.0 setup. Renaming is disabled because declaration names are part of
the contract. This was added after the primary comparison and covers
every held-out file.

| Project | Physical lines | UTF-8 bytes | Normalized parse | Kernel contract |
| --- | ---: | ---: | --- | --- |
| [Cantor](../results/golf/proofspeed-cantor.json) | 75 → 3 | 3,366 → 1,477 | Matched | Identical theorem values, no reduction in kernel allocations |
| [Landauer](../results/golf/proofspeed-landauer.json) | 122 → 1 | 4,675 → 2,505 | Matched | Rejected |
| [Stepping Stones](../results/golf/proofspeed-stones.json) | 722 → 20 | 34,458 → 28,350 | Matched | Rejected |

Only Cantor reached the paired replay stage. The other two trials supply
source sizes. A successful parser comparison does not establish equality
of the elaborated declaration tables.

### What the rejected edits changed

A [diagnostic rerun](https://github.com/nazeeh111/ProofSpeed/actions/runs/48951841309)
recreated all six unsuccessful control trials, without changing the optimizer
or using new inputs. All six failed at the original stage. This check adds
no timing samples. The GRH layout outputs also matched their original
candidate SHA-256 digests.

- The [Cantor](../results/diagnostics/cantor.json) model edit gained a transitive
  axiom. The [Stepping Stones](../results/diagnostics/stones.json) model edit
  left goals open on line 126.
- The tactic batch removed one internal declaration from
  [Landauer](../results/diagnostics/landauer.json). In Stepping Stones it
  removed 26 internal declarations and added five. The contract covers
  generated helpers.
- The two rejected layout trials preserved the declaration names but
  failed structural comparison. The recorded evidence does not isolate
  which expression or binder metadata changed. Rejection under this strict
  interface does not imply that the underlying mathematics is invalid.

To reproduce just these decisions, run the
[layout workflow](../.github/workflows/golf.yml) in `diagnose` mode. The
[harness](../bench/rejections.py) uses the same input pins and refactors
and reports aggregate declaration changes without copying the proof files.

### Separate large-file comparison

The [additional selection](../bench/SPLIT.md#separate-large-file-follow-up)
uses the complete 7,909-line [Haridis arrangements file](https://github.com/sntntHb/form-20619-haridis-arrangements/blob/d2d76ee28405a79016d5dd455bcf5eeba27a6409/FORM20619Arrangements.lean).
Its author, repository and local declarations are separate from the
development projects and first three held-out modules. The pin and rules
were [committed before measurement](https://github.com/nazeeh111/ProofSpeed/commit/10bc1a1315b6a3735527b2a0b0922cb3e911b225).
The earlier source inventory included this file. This selection deliberately
tests a larger single module with no explicit imports.

The comparison runs all seven passes automatically and uses a
[typed consumer](../bench/consumers/arrangements.lean) of the incidence
bound and classification theorem. The separately
[frozen refactoring](https://github.com/nazeeh111/ProofSpeed/blob/2d7adbb/bench/refactors.json)
uses transitivity and commutativity to reuse two cancellation laws.
The same two [proof terms](../bench/arrangements-refactor.json) are stored
separately to preserve the first three controls' original input checksum.
The other controls use the previous layout and tactic tools.

The [compiler](../results/large/proofspeed-arrangements.json) completed
all 24 selected search sites and proposed six edits. The contract rejected
the candidate. The original 925 entries stayed in place. Five fresh
original measurements gave a kernel median of 2.68 seconds. The importer
checked both public geometry results and printed the expected axioms.
This outcome is separate from the primary three-project comparison.

The [matched controls](../results/large-controls/proofspeed-arrangements.json)
include three additional trials. The layout edit left all proof
values unchanged. The one-shot model edit changed both proofs and moved
median kernel replay from 2,706.28 to 2,705.44 ms, below the 5% threshold.
tryAtEachStep ran for the entire 40-minute allowance without returning
a batch. A [separate retry](../results/large-retry/proofspeed-arrangements.json)
on the same source reached its 160-minute limit too. It used 1,215 MiB
peak resident memory. Neither timeout supplied candidate replay timings.

The [source profile](../results/source-costs/arrangements.json) also
separates work from the number of reductions. The largest allocation
count, 444,510, belongs to `five_six_lift_add_one`, which had 673
unfolds. A helper of `haridis_equality_case_T2_classification` had fewer
allocations but 9,135 unfolds. The one sharing proposal and five tactic
certificates targeted two other theorems.

The [external layout tool](../results/golf/proofspeed-arrangements.json)
reported 128 parser errors on its comment-stripped input, starting at
line 54, column 9. The
[pinned joiner](https://github.com/user8485720/grh-golf-entry/blob/18efe4cdfb90f3a4d895aca766377f3c61f831dc/tools/join_tactics.py#L186-L190)
exits at this stage, before producing a candidate. The benchmark records
this as inapplicable. No candidate size, timing or failed kernel check
is inferred from it.

## Separate transfer study

We [pinned three more projects](https://github.com/nazeeh111/ProofSpeed/commit/973c5276c5c8dc8e82c5e6869f949b32246d535f)
and [fixed their consumers and controls](https://github.com/nazeeh111/ProofSpeed/commit/db919e640e4c466e39f5146968f3ab7906111619)
before running the compiler. This [targeted study](../bench/SPLIT.md#transfer-to-three-additional-repositories)
favored standalone files with more occurrences of `omega`. It is separate
from the primary three held-out projects. All three modules were compiled
from their exact upstream source on Lean 4.36.0. Binomial and Resolution
were ports from earlier toolchains.

| File | Entries | Diagnostic theorems | Eligible tactic sites | Baseline Lean kernel | Lean4Lean | Nanoda |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | 204 | 151 | 9 | 467.81 ms | 1,422.11 ms | 674.21 ms |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | 34 | 21 | 0 | 52.78 ms | 374.64 ms | 178.79 ms |
| [Resolution](../results/transfer/proofspeed-resolution.json) | 104 | 43 | 1 | 16.63 ms | 361.64 ms | 76.77 ms |

All seven passes were enabled. No candidate survived discovery on any
of the three files. The table shows medians of five fresh measurements
of each original. Each emitted fallback built and passed its typed
consumer. No timing was assigned to an absent candidate. The
[full comparison index](results.md#transfer-study) includes process time,
peak RSS, closure export, expression counts and lines for every available
control.

- In [At-most-one encodings](../results/source-costs/amo.json), the busiest
  instrumented theorem by allocation count was a helper of
  [`seqCounter_len`](https://github.com/jascal/thr2-monotone-lower-bound/blob/4c3ea3478b1b79bea3e31b34aa489d9246fa5bad/Bound/Amo.lean#L179-L181).
  Its 7,208 unfolds included 504 uses of `List.rec`. Searching nine eligible
  sites yielded no replacement.
- The [Binomial profile](../results/source-costs/binomial.json) ranks
  `binom_symm_of_le._proof_1_6` first. The
  [symmetry proof](https://github.com/siqiliu-tsinghua/tautology/blob/261012c7540673d59a4015371b7618b7573d43da/Tautology/Nat/Binomial.lean#L108-L133)
  uses recursive equations. The editor accepts simple declaration values,
  so the presence of `omega` alone does not imply an editable tactic site.
- The [Resolution profile](../results/source-costs/resolution.json) ranks
  the generated `checkGo.eq_def` first. The
  [GRH layout tools](../results/transfer-layout/proofspeed-resolution.json)
  took the file from 234 to 13 lines. Median stock kernel time changed
  from 16.51 to 16.49 ms. Four compiled theorem bodies changed and the
  trial failed both the time and allocation requirements.

The [manual edits](../bench/transfer-refactors.json) were separated from
the earlier refactoring file after collection so the original holdout's
file digest remains reproducible. The [test](../tests/test_transfer.py)
reconstructs the exact combined bytes used in the run. For Binomial,
both the manual and tactic-tool changes checked, but neither met the
kernel threshold. For Resolution the tactic tool changed three proofs
and missed the threshold.

A [diagnostic rerun](https://github.com/nazeeh111/ProofSpeed/actions/runs/49030433527)
repeated all five contract rejections without changing the timings. The
model edits removed one declaration each in
[At-most-one](../results/transfer-diagnostics/amo.json) and
[Resolution](../results/transfer-diagnostics/resolution.json). The tactic
tool removed six internal declarations in At-most-one. The layout tools
kept the names in At-most-one and
[Binomial](../results/transfer-diagnostics/binomial.json), but the exact
declaration comparison failed. The diagnostic records do not establish
which field differed.

The [source explanation example](cli.md#follow-a-generated-proof) uses a
fresh profile to locate the Binomial helper by its callers. These source
links add context to the original measurements. They leave the eligible
edit sites and the recorded benchmark untouched.

Reproduce the main comparisons with
`python3 bench/compare.py amo --work .work/amo --out .work/amo-results --repeat 5`.
Use `binomial` and `resolution` with new directories for the other two.
The hosted comparison accepts `cohort=transfer` and `suite=all`. The
separate source-compaction workflow accepts each case name as its mode.

## Additional arithmetic proofs

Four [additional arithmetic files](../results/exploratory/) from one OEIS
repository are exploratory. A000224 had no matches. A008578's eight
proposals did not survive isolation. Instrumented search failed on A071685
and A077866. Their upstream builds and fallback packages passed. Search
failures are separate from evidence of no applicable rewrite.

A [later search with smaller batches](../results/search-retry/) completed
24 of 24 sites in A071685 and 21 of 24 sites in A077866. It found five
and eight candidate edits respectively. Neither group passed isolation.
Both original files stayed in place. The incomplete search does not rule
out an applicable proof at an untested site.

## GRH editions

Both [upstream editions](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207)
use Lean 4.35.0 and [Mathlib 56a00585](https://github.com/leanprover-community/mathlib4/commit/56a005855ea17e0b0958f73ec801ae140b0a1679).
The [lexical inventory](../results/grh/sources.json) found 803 readable
modules and 794 compact modules reachable from Main. Physical source lines
were 477,124 and 112,827 respectively. Lexical reachability is separate
from checking coverage.

The [readable](../results/grh/grh-sample.json) and
[compact](../results/grh/grh-compact-sample.json) sample records cover
two matched module paths, three fresh measurements per edition, on separate
hosted runners. Public theorem roots and module content differ across
editions. These comparisons cannot establish statement equivalence or a
causal effect of compression.

| Module | Readable kernel | Compact kernel | Readable whole Lean | Compact whole Lean |
| --- | ---: | ---: | ---: | ---: |
| GaloisDefs | 105.04 ms | 135.41 ms | 1.97 s | 3.27 s |
| ProjectiveSpace | 2.23 s | 12.59 s | 4.17 s | 15.82 s |

In compact [ProjectiveSpace, line 224](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/Geometry/ProjectiveSpace.lean#L224-L233),
`ProjSpace.exists_isHomogCoords` constructs a point from a localization
map and uses a conversion of homogeneous coordinates. Its diagnostic
recheck unfolded constants 687,980 times, including `Membership.mem`
86,416 times. The two whole modules recorded 504,402 and 2,163,932
diagnostic unfolds respectively. See [the manual proof experiments](../bench/geometry/)
for the distinct question of replacing a proof inside one fixed edition.

### Full local graphs

The [project comparison](projects.md) covers all 803 and 794 local modules.
It records the root types, downstream clients, declaration inventories,
independent checkers and replay work that changes after recompilation.
[Rebuild the graphs](project-checks.md) for separate stock replays, controlled
pairs on the same host and diagnostic rechecks of the changed proofs.
These checks have a different scope from timing only the final wrappers.

The single-run tables use separate hosts. To assess a complete package,
the [paired protocol](../bench/SPLIT.md) compares two builds of the same
edition on one runner per experiment. The stock comparison alternates the
order over four pairs and records both kernel and whole-process time.
The independent comparison runs three pairs of fresh exports and Nanoda
checks. Each export must match the recorded digest for that exact build.
The full-package decision can veto an accepted module. A whole-project
gain of 5% is not required. The edited module already had to clear that
threshold. A timing from another host cannot override the paired checks.

Lean4Lean has two distinct modes in the graph records. A single invocation
can cover multiple local modules. The isolated mode starts a fresh process
per module and verifies its declaration count against the stock replay.
For that mode the report gives the sum of process times and the highest
individual peak RSS. Repeated imports contribute to the sum. Processes
on different hosts can overlap. [The reproduction guide](project-checks.md#measure-fresh-processes)
explains how to run both modes. A failed invocation supplies no timing.

In the first compact isolated comparison the sum of process times was
about 35% higher for the automatic build. Of the extra 1,521 seconds,
about 1,501 came from modules whose proof expressions agreed. The two
runs used different hosts. We then added [matched Lean4Lean pairs](project-checks.md#pair-lean4lean-on-the-complete-import-graph)
as another veto for both complete packages. This later check cannot
approve a rewrite that failed any other requirement.

### Five-root exports from complete upstream builds

Both editions built through `Main` in the [original full run](https://github.com/nazeeh111/ProofSpeed/actions/runs/48936320918).
Each column below is one fresh observation on a separate runner. Lean's
module replay and Lean4Lean cover only the five declarations in `Main` with
imports already available. The export and Nanoda cover all declarations
reachable in the five-root export, including imported dependencies. Peak
memory is process RSS in MiB. The time unit switches to seconds for the
longer phases.

| Scope | [Readable](../results/grh/grh-full.json) | [Compact](../results/grh/grh-compact-full.json) |
| --- | ---: | ---: |
| Frontend load | 4,224.64 ms | 2,785.54 ms |
| Elaboration of the five commands | 199.97 ms | 177.95 ms |
| Lean kernel, five declarations | 0.59 ms | 0.50 ms |
| Lean replay process | 3.18 s · 8,050.36 MiB | 2.03 s · 7,764.89 MiB |
| Lean4Lean | 9.27 s · 7,651.44 MiB | 4.00 s · 7,345.89 MiB |
| Export process | 273.00 s · 12,963.78 MiB | 235.65 s · 13,727.04 MiB |
| Export bytes | 4,486,595,522 | 5,173,283,067 |
| Exported theorems | 177,375 | 165,588 |
| Nanoda declarations | 222,117 | 209,639 |
| Nanoda | 1,859.06 s · 5,731.86 MiB | 1,744.92 s · 7,036.54 MiB |

Both runs reported successful type checking and a Nanoda printer warning
with the first adapter. They predate the stronger printer and axiom checks.
The [subsequent exports](projects.md#single-observations-on-separate-runners)
of both original editions and four variants passed the stricter checks
with zero printer errors.
The much shorter compact sources produced a larger five-root export. The
module's own reachable-constant count and the exporter's declaration count
are separate measurements. Neither elapsed time for the five wrappers
measures the cost of replaying the complete local project.

## Replaying the checked libraries

The [4.36.0 packages](../checked/) contain a copy of the original source,
the measured edit and a declaration map. The release job requires the
[original recheck](../results/recheck/) and a separate
[validation run](../results/validation/) to agree on the source bytes,
changed declarations and export digests and to pass the performance gate.
A new build checks the selected proof against upstream, replays the exported
bytes, rolls back a disposable copy and imports the two packages into a
separate Lake client.

The [4.35.0 package records](../results/packages/) bind the GRH trials
to tested archives, including historical checks for the two withheld
variants. The release manifest lists the actual uploaded subset. The [downstream receipts](../results/imports/)
compare an actual upstream importing file against its old compiled form,
including every proof body. The variants of each edition
share module names. Install one version of
a module at a time. See [the GRH case study](grh.md) for commands and
per-trial outcomes.

## Reproduce

To regenerate the published HTML, CSV, tables and figures without
network access or Lean, extract the evidence archive in a new directory.
Run the following commands from its `ProofSpeed` directory. This uses
Python 3.11 or newer and only its standard library.

```sh
python3 -I bench/tables.py
python3 -I bench/project_tables.py
python3 -I bench/figure.py
python3 -I bench/report.py
```

The last command writes `dist/ProofSpeed.html` and
`dist/measurements.csv`. The release verifier compares their bytes
and the regenerated documentation with the published files.

Use the [installation steps](cli.md) to build the matching probe and
Lean4Lean, including for 4.35.0. The [comparison workflow](../.github/workflows/compare.yml)
pins the Linux runner and release archive hashes. The [GRH workflow](../.github/workflows/grh.yml)
records the separate Mathlib setup. Each benchmark uses a fresh work path.

```sh
python3 bench/fetch.py tryAtEachStep .work/try
(cd .work/try && lake build tryAtEachStep)
export PROOFSPEED_TRY="$PWD/.work/try/.lake/build/bin/tryAtEachStep"
python3 bench/compare.py cantor --work .work/cantor --out .work/cantor-results --repeat 5
python3 bench/compare.py raft --work .work/raft-run --out .work/raft-results --repeat 5
python3 bench/tables.py
python3 bench/project_tables.py
python3 bench/figure.py
python3 bench/report.py --out dist
```

The last four commands regenerate the comparison tables, figures,
offline interactive report and CSV from the committed JSON. They need only Python. The CSV stores the native units and
counts, medians, minima and maxima. Missing readings are empty. A single
observation is labeled separately in the report. The [receipt reader](../bench/collect.py)
reassembles per-round blocks and verifies their serialized SHA-256 against
the corresponding source artifact. Reports also preserve run numbers,
checker binary digests when recorded, source pins and the distinction
between workflow evidence and local checks.

For a GRH sample, switch to Lean 4.35.0 and its probe, then run the following
with adequate memory and disk. Repeat for `grh-compact` in a separate tree.

```sh
python3 bench/fetch.py grh .work/upstream --lean 4.35.0
(cd .work/upstream/grh && lake exe cache get)
python3 bench/grh.py .work/upstream/grh .work/grh-results --repeat 3
python3 bench/corpus.py .work/upstream .work/sources.json
```

Some early receipts include one Nanoda pretty-printer error after successful
type checking. Its default axiom printer had no output destination. The
release driver provides stdout, rejects any printer error, and compares
the printed axioms with the export. The released closures were rechecked
under that stricter rule. This changed the adapter, without patching any
checker. The [Nanoda configuration](https://github.com/ammkrn/nanoda_lib/blob/4c544ed4099c8227f07d5de77ad1e69fb0740a27/src/util.rs#L875-L935)
and [printer](https://github.com/ammkrn/nanoda_lib/blob/4c544ed4099c8227f07d5de77ad1e69fb0740a27/src/pretty_printer.rs#L350-L389)
explain the historical warning.

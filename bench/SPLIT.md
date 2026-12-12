# Evaluation split

The [cohort](cohort.json) fixes both source revisions and input bytes.
Optimization development used the synthetic triangular count, one Raft
log-continuity module and Batteries finite-index lemmas. GRH has its own
[paired protocol](pins.json). None of those files contributes to a held-out
aggregate.

The three held-out repositories are disjoint from one another and from development
by owner and project. They exercise diagonalization, bit erasure accounting and
a discrete geometric bound. Their selected files share no nonstandard import
closure with development. Selection used repository metadata, pin, licensing,
import counts, file sizes and theorem counts. The Lean standard library is
common infrastructure. This is a small structural split, without a claim of
random sampling or independence from model training data.

For each held-out module, keep the upstream source as the baseline. Compare
the frozen compiler with layout compaction, one same-model manual refactoring
and applicable suggestions from tryAtEachStep with exact?. Report missing
suggestions, unchanged proofs, invalid candidates and regressions. Include
every selected module. Do not tune the optimizer on these outcomes.

The two standalone adapters compile unmodified files under the recorded module
names in dependency-free Lake projects. Raft's project pins Lean 4.28.0, so the
measurement is a source port to 4.36.0. Landauer has no imports and its original
monorepo uses a local package path. The adapter needs only the standard library.

## Exploratory extension

The four files in the OEIS repository form a separate, single-project
experiment. We selected the repository after looking for arithmetic-heavy
Lean proofs with no imports and included every Lean file at the pinned
revision. Its README identifies Lean 4.36.0. Each standalone package uses
that release, checks the exact upstream source bytes, and imports a named
result in a small consumer. There is no independent holdout claim for this
selection. It cannot increase the number of held-out successes.

## Later trials

The source-compaction comparison and the smaller-batch search retries
are labeled separately from the first run. The GRH field and quotient
passes were developed with access to the GRH source and timings. The
stricter rejection of consistently slower trials was added after seeing
the early GRH measurements. It can only withhold a previous approval.

For future iterations, use these examined projects as regression cases.
A new claim on untouched projects needs a separately chosen cohort, with
its selection and rule freeze recorded before looking at the results.

## Complete library follow-up

The initial full stock graph readings were taken on separate hosts. The
automatic compact graph used fewer kernel allocations yet took longer on
its runner. After observing that conflict, before collecting a successful
four-pair comparison, we set a separate release veto for complete archives.
Both sides must use the same matched builds and the same host for all
eight fresh processes. Alternate the leading version by pair. Include all
four pairs and measure both whole-process and internal kernel time.

Withhold the complete archive if allocations do not fall, if either median
time rises by more than the larger of 10% and 5 ms, or if median peak RSS
rises by more than the larger of 5% and 1 MiB. Also withhold it if a
metric regresses in every pair by more than both 1% and its absolute
floor. These are the same slowdown thresholds used for module selection.
The minimum 5% gain applies to the transformed module. The whole graph
also contains hundreds of unaffected modules. Its paired measurements
cannot turn a rejected module into a release candidate.

This check is exploratory. The decision rule was informed by the earlier
single runs. We report different-host independent checker measurements
separately.

### Independent follow-up

After collecting the separate Nanoda readings, before the independent
pairs, we extended the complete archive veto to export and Nanoda. The
separate check of the automatic compact edition took longer, making a
matched comparison important. Use three alternating pairs per variant,
original first in rounds one and three. Each observation runs a fresh
export, checks its exact digest and declaration metadata and runs a
new Nanoda process on those bytes. Require the same median and every-pair
time and RSS limits for each process. The two complete distributions must
also have passed the stock graph check above. The one-host Lean4Lean
measurements in the module trials remain separate from the project-level
Lean4Lean runs.

## Separate large-file follow-up

The first three held-out results remain fixed. One additional test uses
the sole Lean file of [FORM 20619](https://github.com/sntntHb/form-20619-haridis-arrangements/tree/d2d76ee28405a79016d5dd455bcf5eeba27a6409).
It has a different owner and no imports. It was in the earlier source
inventory. Its release pin, permissive license, single-file structure,
7,909 lines and more than 300 theorem or lemma commands made it a useful
larger case. This is a deliberately chosen structural test. Do not pool
it with the first three projects or claim random selection.

Use the optimizer and acceptance rules from
[1a88e8d](https://github.com/nazeeh111/ProofSpeed/commit/1a88e8d).
Use all seven passes including `ext` and `lift`, with no hints, the same
24-site search budget, five fresh pairs and all three additional checkers.
Record the first decision, the cost of a retained original, coverage and
any failures. No pass, candidate or threshold may be tuned on this file.

Before observing compiler outcomes, freeze one manual refactoring by the
same coding model, using at most two proof bodies. Compare that choice,
layout compaction, tryAtEachStep with exact? and the pinned GRH layout
tools separately against the original with the same contract and five
pairs when applicable. Report inapplicability and failed controls.
Use a downstream file with a public result and its printed axioms.
Do not alter the source to make it fit a benchmark.

## Matched Lean4Lean follow-up for complete packages

The separate per-module Lean4Lean trials used different hosts. For the
automatic compact build the sum of process times rose by about 35%.
The increase was concentrated in the 786 modules with unchanged proof
values. Before running the paired Lean4Lean comparison, we added one
more veto for the two automatic complete archives. It cannot turn a
failed trial into an acceptance.

Use three paired rounds on the fixed original and automatic build for
each edition. Run every local module in its own fresh process against
its imports. Assign the sorted module names cyclically to four workers.
Both versions of one module run consecutively on the same worker.
Alternate the leading version by position within the worker, worker
number and round. Report all three sums of wall time and the highest
single-process RSS of each round. A sum across workers includes repeated
imports and startup. It is not elapsed time for the workflow.

Apply the same median and consistent-slowdown thresholds to each
edition's total process time and peak RSS as for export and Nanoda.
Report the eight changed modules separately as a diagnostic. As with
the other whole-project comparisons, this is a post-selection safeguard.
The two supplied-term variants have no complete source release candidate.

### Dedicated jobs for the readable edition

The readable run lost the worker assigned to
[`PeriodCoefficients`](../docs/project-checks.md#investigate-an-interrupted-checker).
In a separate diagnostic, the unmodified checker reached a 30-minute
limit while checking the last definition. Six invocations of this
module alongside the other 200 on that worker risk exceeding the
355-minute job budget. We set the following recovery procedure before
starting a new comparison. No results from earlier workers carry over.

Keep the original four lists and order within every pair. Give this
one module a separate job per round, with temporary swap and a 160-minute
limit per process. Each job still runs both sides sequentially on one
machine. All seven jobs must match on the build, object files, checker,
protocol, source revision and workflow run. Use the original position to
merge each of the three pairs into its list.

Only a complete comparison can pass. A timed-out process, nonzero exit
or declaration coverage mismatch vetoes the complete archive. In that
case retain the six attempt records and report the 802 other modules on
both sides as a separate, incomplete result. Keep all changed modules in
this subtotal. Never assign a time to unfinished work or use the 802
modules as a substitute for the full comparison. A lost job is pending
until retried or diagnosed.

## Transfer to three additional repositories

This is a separate, targeted follow-up to the primary holdout and the
large-file trial. Freeze the optimizer, proposal limits, contract and
performance thresholds at [6e8cd85](https://github.com/nazeeh111/ProofSpeed/commit/6e8cd8557a2ebf639d349027c208fd5125933266)
before running any of these three projects. Use all seven existing passes
and no hints in the compiler trial. No new optimization rules, edits,
parameters or exclusions may depend on the outcomes. Do not add these
files to the primary aggregate.

We looked for permissively licensed Lean projects that describe themselves
as using no Mathlib, with distinct owners and topics. We inspected four
repositories with release pins between 4.30 and 4.36. Among standalone
files with at least five public theorem or lemma declarations and at most
300 kB, prioritize more occurrences of `omega`, then more theorems, then
more lines. This intentionally favors files where tactic compression
might apply. Only standard Lean imports are eligible. The screen found no
such file in HEKPYTO/CLIFFORD-TABLEAU-KERNEL at
`5daa25e8e3ba74be548f74aa1d237b6a83d4620d`. The other three give the
[transfer inputs](cohort.json). We did not measure candidate costs or
check any proposed proof before choosing these files.

- **AMO** checks at-most-one encodings in the circuit lower-bound project.
- **Binomial** develops Pascal's recursion and identities.
- **Resolution** verifies a resolution checker used in a Schur number proof.
  It is included even though the screen found no `omega` occurrences.

Use the exact upstream bytes in standalone Lake projects on Lean 4.36.0.
Binomial and Resolution are source ports from 4.30.0 and 4.33.1. Include
port failures, unmodified proofs and timeouts. Before measuring, freeze
a downstream consumer and one unaided manual refactoring of at most two
source proofs per module by the same coding model. Compare the original,
layout compaction, manual edit, tryAtEachStep with `exact?`, and the
upstream GRH layout tools with the same five-pair protocol where
applicable. Preserve the original measurements for every case. The
machine checks and consumer results govern what can be claimed.

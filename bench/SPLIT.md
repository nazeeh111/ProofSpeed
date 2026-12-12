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

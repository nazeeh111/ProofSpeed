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

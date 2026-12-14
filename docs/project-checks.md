# Recheck a complete GRH project

The [module comparison](grh.md) is the right place to start for the cost of
one rewrite. This longer experiment asks whether the same change survives
recompilation of the rest of the project, which end results use the proof
and how much time each kernel spends on the larger workload.

The commands use a POSIX shell with GNU tar and zstd. Use the
[Lean 4.35.0 probe and Lean4Lean instructions](cli.md#toolchain-and-project-limits).
Allow hours for the builds, adequate disk for multiple checkpoints and
enough memory for Mathlib. The first measured full exports used about
13 GiB of resident memory and wrote between 4 and 6 GB each. The final
dependency check consumes the export locally before deleting it. Only
restore checkpoints you trust. A digest detects accidental damage and
does not establish that compiled objects are trustworthy.

## Inspect the maps without building Lean

Download `ProofSpeed-v0.1.0-maps.tar.gz` from the
[release](https://github.com/nazeeh111/ProofSpeed/releases/tag/v0.1.0).
Use the matching checkout or extracted evidence archive. The first
command checks the raw JSON digests, every module count, the list of
changed proofs and each transitive axiom allowance against the recorded
comparison. It needs Python 3.11 or newer. The second example uses
`jq` to list the affected proofs in the automatic readable run.

```sh
python3 -I bench/maps.py --verify ProofSpeed-v0.1.0-maps.tar.gz
tar -xOf ProofSpeed-v0.1.0-maps.tar.gz ProofSpeed/maps/grh-lift.json |
  jq -r 'to_entries[] | .key as $module | .value[] | select(.changed) |
         [$module, .name, .original_value_nodes, .value_nodes] | @tsv'
```

The archive index maps recipe names to builds, structural comparisons,
entry counts and file digests. Each file is keyed by module. The same
name can occur in two sibling modules. Each entry records its universe
parameters, type and value hashes, sizes, original and final axiom lists,
and whether its body changed. The `changed` bit comes from comparing
actual Lean expressions. A runtime-only entry has null axiom lists.

These maps are evidence for experiments, including trials whose complete
source archives may be withheld. Check `grh_complete` and
`grh_complete_withheld` in `release.json` for distribution decisions.
Checking a map against the published records does not run a kernel.
Use [verify-tree](cli.md#compare-two-complete-projects) to reconstruct
one from two independently built projects.

## Build both alternatives

Use new output directories. Local runs create a temporary clone at the
recorded commit for each operation, sharing only the prepared external
package store. The `--disposable` option used by the hosted runners edits
their throwaway clone directly. Leave that flag off locally.

```sh
ulimit -s unlimited
python3 bench/fetch.py grh .work/input --lean 4.35.0
project="$PWD/.work/input/grh"
(cd "$project" && lake exe cache get)
python3 bench/whole.py "$project" .work/base base --keep
python3 bench/whole.py "$project" .work/before original --resume .work/base --keep
python3 bench/whole.py "$project" .work/after grh-lift --resume .work/base --keep
```

The starting checkpoint excludes the edited module and every transitive
importer of that module. Its 519 readable modules can be shared by the two
runs. Each then builds 284 local modules through `Main`. In the compact
edition the corresponding counts are 675 and 119. The graph is computed
from the [inventory](../results/grh/sources.json). Every source digest is
checked against the pinned checkout before substitution.

The harness builds in batches of up to 32 modules. If the time budget
expires, `state.json` records `complete: false`. Resume the same case into
a new directory with `--resume` pointing to the partial result. Use the
last completed directory for each subsequent command. A base checkpoint
alone cannot be used for a complete replay. Each non-base build must pass
a typed client, axiom checks and replay of `Main` in Lean and Lean4Lean.

## Verify the entire interface

```sh
python3 bench/whole.py "$project" .work/interfaces grh-lift \
  --resume .work/after --reference .work/before
```

The [comparator](../bench/interfaces.py) checks both compiled tables for
each module, including definitions, universes and generated declarations.
It locates different proof values and replays every affected module against
the reference parents, with the per-declaration axiom test. The counts in
`interfaces.json` follow lexicographic order of module names in that
edition. See [how the check composes](contract.md#comparing-complete-builds).

## Measure fresh processes

```sh
for side in before after; do
  recipe=original
  if [ "$side" = after ]; then recipe=grh-lift; fi
  dir=".work/$side"
  python3 bench/whole.py "$project" "$dir-lean" "$recipe" --resume "$dir" --replay
  python3 bench/whole.py "$project" "$dir-nanoda" "$recipe" --resume "$dir" --kernel nanoda
  python3 bench/whole.py "$project" "$dir-l4l" "$recipe" --resume "$dir" \
    --kernel lean4lean --graph "$dir-lean/graph.json"
done
```

- **Lean** loads external imports once and replays all local modules in
  dependency order. `graph.json` includes per-module kernel times, counts,
  allocations and source digests. The `used_by` map traces actual references
  from the five public theorems to selected local proofs.
- **Nanoda** checks a new five-root `leanexport` closure. The driver verifies
  the printed axioms against the export and the original consumer. It checks
  the count against the declaration records in the actual byte stream.
- **Lean4Lean** runs in a separate process with the prefixes `Lib`, `New`,
  `Statements` and `Main`. Its module list and total declaration additions
  must match the stock graph. This checker loads dependencies for each module.

To measure Lean4Lean in a separate fresh process for every local module,
use the additional mode below. All local module names in these two pins
are disjoint under prefix matching. Each check requires the exact module
name and the exact count of kernel additions.

```sh
python3 bench/whole.py "$project" .work/before-l4l-files original \
  --resume .work/before --kernel lean4lean-files --graph .work/before-lean/graph.json
```

The hosted version distributes the sorted module list cyclically over two
or four runners. Each checks its modules sequentially. We added the
four-runner option after repeated interruptions of the readable project.
The collector requires all disjoint lists, the same checker and matching
hashes for every local object part. It reports the **sum of subprocess
times** and the **maximum per-process peak RSS**. These aggregates include
repeated startup and import costs. They are distinct from elapsed time on
one machine and from the memory used by concurrent checkers. The raw
records retain each process and its module.

Single-process attempts on the
[readable automatic](https://github.com/nazeeh111/ProofSpeed/actions/runs/48965664589),
[readable supplied](https://github.com/nazeeh111/ProofSpeed/actions/runs/48965067855),
[compact original](https://github.com/nazeeh111/ProofSpeed/actions/runs/48965670101),
[compact automatic](https://github.com/nazeeh111/ProofSpeed/actions/runs/48965676536)
and [compact combined](https://github.com/nazeeh111/ProofSpeed/actions/runs/48965682609)
builds ended with exit 143. GitHub reported a loss of communication
with the [readable original runner](https://github.com/nazeeh111/ProofSpeed/actions/runs/48965659197).
The notices do not establish a cause.
There is no time or memory estimate from a terminated process. The
isolated jobs use the same per-module protocol for each build. The
[results ledger](projects.md) only aggregates runs with complete coverage.

### Investigate an interrupted checker

In the readable edition, several runs stopped in partition 2 of 4
(partition numbers start at zero). A separate
[diagnostic scan](../results/checker-scans/48984724369.json) ran against
the unmodified project. It allowed 150 seconds and 10 GiB resident memory
per invocation. Of the 201 modules, 200 finished. The scanner stopped
[`PeriodCoefficients`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/PadicComparison/Primitive/PeriodCoefficients.lean)
after 136.23 seconds when its RSS reading passed 10 GiB. This module
belongs to the shared base that precedes the optimized source. The
[stock replay](../results/downstream/48956984652.json) recorded 72 kernel
additions and 17.72 seconds of kernel time for it.

A [focused run with extra disk swap](../results/checker-scans/48990294245.json)
reached its initial 30-minute timeout at 72 logged additions. The last
was [`New.Variety.tiltTheory`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/PadicComparison/Primitive/PeriodCoefficients.lean#L650).
Lean4Lean [prints the name before checking](https://github.com/digama0/lean4lean/blob/b73a4e74c5a6ac59800d64c08f79d3f3b746dd0c/Lean4Lean/Replay.lean#L131-L144).
Sampled maxima reached 14.33 GiB resident and 7.29 GiB swapped. We
then increased the diagnostic timeout and enabled compressed swap on
runners that support it. The [140-minute run](../results/checker-scans/49010812551.json)
had 24 GiB of compressed swap capacity plus disk swap. It also reached
the time limit. Its peak RSS reading was 14.05 GiB and the largest sampled
swap reading was 26.49 GiB. The two maxima need not occur together.

A stock Lean diagnostic gives an independent view of the declaration
named in the log. On the original build of each edition, the profiler
recompiled the source, compared all entries including definition bodies,
then rechecked the definition in a temporary kernel environment. The
object fingerprints match the full-library comparisons. These are
different definitions in different local modules.

| Original source | Definition | Value nodes | Unfolds | Most frequent reductions |
| --- | --- | ---: | ---: | --- |
| [Readable, line 650](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/PadicComparison/Primitive/PeriodCoefficients.lean#L650) | [`New.Variety.tiltTheory`](../results/definitions/grh.json) | 1,629 | 67,109 | `Mul.mul` 6,354, `HMul.hMul` 6,352 |
| [Compact, line 51](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/PadicComparison/Primitive/TiltedTheory.lean#L51) | [`tiltTheory`](../results/definitions/grh-compact.json) | 1,543 | 66,379 | `Mul.mul` 6,310, `HMul.hMul` 6,308 |

Both values construct a theory from a tensor functor and proofs of its
laws. Projections from commutative rings to rings and semirings occur
thousands of times during conversion. These stock counters cannot tell
us which step consumed memory in the independent checker. The compiler
keeps both bodies fixed. To repeat the stock diagnostic after a local
original build, run the following command for either edition.

```sh
python3 bench/whole.py "$project" .work/definition original --resume .work/before --definitions
```

The full profile is under `.work/definition/work/profiles`. Use
`bin/proofspeed explain` with `--source` and `--name` on that file.
The [definition reader](../bench/definitions.py) checks the summary
collected from a hosted run.

On Linux use the original checkpoint to repeat the scan.

```sh
PROOFSPEED_SCAN_PART=2 python3 bench/whole.py "$project" .work/scan original \
  --resume .work/before --kernel lean4lean-scan --graph .work/before-lean/graph.json
```

To study one module, also set `PROOFSPEED_SCAN_MODULE` to its full name.
The focused run raises the timeout to 140 minutes and removes the scanner's
RSS cap. Ensure the machine has enough memory. In the hosted workflow a
focused scan can use temporary swap space on its disposable Linux VM.
Collect a finished diagnostic with `python3 bench/scan_receipts.py RUN_ID`.
The receipt identifies the checkpoint and checker binary. A resource stop
gives a lower bound on resources used. It supplies neither a completed
timing nor evidence that the proof was rejected. The release guard never
uses a diagnostic scan as a successful comparison.

For a compact run, use `grh-compact` for the fetcher and project directory,
a separate set of work paths, and `grh-compact-lift` or
`grh-compact-combined` as the case in all three stages. The latter contains
the five supplied terms. The readable manually supplied alternative is
`grh-pullbacks`. The case name is bound to the source digest in the trial.

For a relocated checkpoint, Lake's trace may contain an absolute path
on the original machine. The [benchmark adapter](../bench/checkpoint.py)
requires one source with the exact package and relative path, the
pinned file SHA-256 and the [Lake input hash](../bench/TraceInputs.lean)
recomputed on the new host. The trace remains untouched. Local compilation
continues to require resolution to the actual input path.

The [manual workflow](../.github/workflows/downstream.yml) uses the same
commands. Each checkpoint is retained for one day. The committed JSON
receipts keep the numerical data and SHA-256 identifiers after the objects
expire. The [collector](../bench/graph.py) reassembles the records, checks
the declared scope and verifies the canonical measurement digest for the
stock graph. The [public tables](../bench/project_tables.py) join results
by build identity. Single, unpaired readings on different machines cannot
support a whole-project performance guarantee.

## Alternate two complete graphs on one host

After a complete build and structural comparison, run the following
follow-up experiment. Use the same recipe as the second build.

```sh
python3 bench/whole.py "$project" .work/pairs grh-lift \
  --resume .work/after --pairs .work/before
```

The [paired runner](../bench/paired.py) checks the graph scope against
the recorded experiment for this recipe. A local rerun uses your own two
builds, records their checkpoint digests and compares their complete
declaration tables. It rejects different changed proofs, even if module
counts and names still agree. Each process loads prebuilt
external objects and replays *all* local modules in dependency order.
The two trees use the same external packages. Four consecutive pairs
alternate the leading version, beginning with the original. There is no
discarded warm-up, cache flush or outlier removal. Peak RSS is measured
separately for every process.

The runner also sums replay work in the modules where compiled proof
values differ, selected by the interface comparison before timing. This
includes downstream elaboration changes even in unedited files. The
subtotal is part of the complete graph time. Its allocation digest covers
the ordered module names and allocation counts for the entire graph.
A different allocation digest is reported even if the replay succeeds.

These are follow-up measurements on development inputs. The same-host
comparison is separate from the module selection rule. Repeated checking
of fixed objects cannot establish how variable a fresh elaboration would
be. The [project results](projects.md) distinguish these pairs from
single observations on different machines.

## Inspect proof changes in unedited clients

For the automatic rewrite, run the same two builds through the diagnostic
pass. This operates separately from any timing decision.

```sh
python3 bench/whole.py "$project" .work/effects grh-lift \
  --resume .work/after --effects .work/before
```

The [diagnostic pass](../bench/effects.py) takes every changed declaration
from the structural comparison. It recompiles the source of each affected
module with the corresponding prebuilt imports and requires all proof
values to agree with that side's earlier build. It reports the sum of
individual unfold counters, the top four reduced constants per proof, the
proof value size, source positions and actual transitive axioms. Separate
frontend measurements include loading and command elaboration. The
[reference reader](../bench/References.lean) looks for direct occurrences
of the tracked laws in compiled proof values, including implicit arguments.
A missing direct occurrence does not rule out a transitive dependency.

## Recheck independent timings on one machine

Use the same pair of complete local builds and an edition with recorded
five-root reference digests. This follow-up requires a large temporary
directory and can take several hours.

```sh
python3 bench/whole.py "$project" .work/independent-pairs grh-lift \
  --resume .work/after --exports .work/before
```

Three alternating pairs use the order original, rewrite, rewrite, original,
original, rewrite. For every reading a new process creates a five-root
export. Its uncompressed bytes and declaration metadata must match the
corresponding reference. A fresh single-threaded Nanoda process checks
the result with the exact axiom list. Neither the transient exports nor
the OS page cache are used to skip a timed process. The timing excludes
reading the export to verify its digest and metadata.

The complete distributions have [additional slowdown checks](../bench/SPLIT.md#complete-library-follow-up).
Single observations across hosts are separate. Early standalone checker runs
used a normal Lake build after restoring a checkpoint. Only records with
`objects` identify every local object part by a combined SHA-256 and verify
that those inputs stayed unchanged. Matched export trials also require the
exact original export digest from the corresponding standalone run.

## Pair Lean4Lean on the complete import graph

For the two automatic builds we ran a separate matched comparison after
seeing the variation among unrelated runners. The original and rewritten
version of each module run consecutively on the same machine. This takes
many hours and does not use the one-process checker mode. From the same
two checkpoints, run

```sh
python3 bench/whole.py "$project" .work/paired-lean4lean grh-lift \
  --resume .work/after --checker-pairs .work/before
```

The command performs three rounds, recording each individual process in
`checker-pairs.json`. The hosted workflow assigns the sorted module names
cyclically to four workers. The local command runs all four lists in
sequence. The order within each pair alternates by round, worker and
module position. A mismatch in worker coverage, input fingerprints,
module identity or the count of declarations checked fails collection.

For the readable edition the hosted `checker-split` phase can separate
one high-memory module. It runs the same command on four workers for
the other modules and on a fresh worker for each of the three remaining
pairs. The original module position determines the order within the
pair. Each job records its process times and peak RSS. The dedicated
jobs also record swap capacity, which can affect the measurements.
`python3 bench/graph.py collect RUN_ID` verifies the results together.
The [recovery rule](../bench/SPLIT.md#dedicated-jobs-for-the-readable-edition)
explains how to interpret an incomplete record.

A complete round's time adds every subprocess duration across workers.
Its RSS is the largest peak of any one process. The reported changes
compare medians of the three complete rounds. The separate subtotal uses
only modules with changed theorem bodies. The
[complete-package rule](../bench/SPLIT.md#matched-lean4lean-follow-up-for-complete-packages)
applies to all modules.

## Assemble a complete Lake library

Once the paired builds refer to the same edition and pass the structural
comparison, use the following command for the automatic readable variant.
For the compact case use its corresponding build directories and recipe.
The verifier inventories all module names, proof values and axiom sets
before packing the ordinary Lean sources.

```sh
python3 bench/whole.py "$project" .work/full grh-lift \
  --resume .work/after --library .work/before
```

The source archive includes the upstream copyright, license, attribution
and exact pins. It contains the transitive local imports of `Main`.
The separate upstream challenge template is outside this graph and
contains an admission. It and its Lake target are excluded. For each
declaration, `proofspeed/declarations.json` lists the original and
rewritten axiom sets, universes and value sizes, grouped by module.
The recorded `changed` flag comes from structural expression comparison.
A null axiom set marks a compiler-only entry. The file names and expression
hashes help locate entries, including copies in sibling modules.

The [clean installation check](../.github/workflows/full-package.yml)
builds every source file from the extracted package with no existing
dependency cache, then runs the default Lake build. It compares every
compiled declaration with the measured variant, imports the library in
a separate project, replays the complete graph and sends a fresh export
to Nanoda. The five-root export must have the original measured digest
for that variant. Finally the test restores the edited file on its
disposable copy.

A [separate rebuild of the compact distribution](../results/distributions/grh-compact.json)
used the archived source, shared only the external packages and checked
the resulting graph against the original build. It compared all 52,272
map entries, found 15 changed proof bodies and checked a consumer on
each side. Nanoda accepted the five-root export. This check sorts the
roots by name, so the export can differ byte-for-byte from the cold
installation's export in its pinned order. The release verifier checks the
archive digest, the original build identity, the changes, the consumer,
the declaration counts and the axiom sets against the recorded trials.
See `grh_distribution_checks` in `release.json` and the
[commands for a local comparison](grh.md#import-the-complete-compact-edition).

A missing run cannot approve a library. A conclusive installation failure
can be recorded with `python3 bench/fullcheck.py --collect-rejection RUN`
after diagnosis. Only a completed check of the exact archive with a
failure notice qualifies. The release manifest records the reason and
links the pinned original. Pending work remains separate from a rejection.

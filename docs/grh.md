# Checking the two GRH editions

ProofSpeed targets specific expensive modules in the
[pinned GRH repository](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207).
Both editions use Lean 4.35.0 and [Mathlib at 56a00585](https://github.com/leanprover-community/mathlib4/commit/56a005855ea17e0b0958f73ec801ae140b0a1679).
The readable project puts the pullback laws in `Lib.General.Geometry.LineBundles`.
The compact project puts them in `Lib.General.Geometry.ProjectiveSpace`.
Each rewrite is measured against its own unmodified edition. Never subtract
rows from different experiments to estimate a gain.

## What the compiler discovered

The `ext` and `lift` passes run together without a theorem list, proof
hint or reference edition. The first pass finds a structure equality
with expensive conversion and tries its extensionality lemma. The second
looks for a quotient of indexed representatives. It finds an existing law
on the representatives and a commuting theorem that moves the operation
through their quotient map. These passes were designed after inspecting
GRH. Their results measure development workloads.

In the [readable patch](../bench/geometry/grh-lift.diff) and
[compact patch](../bench/geometry/grh-compact-lift.diff) each pass finds
two edits. For `Pic.pull_comp`, the compiler obtains a representative,
rewrites the pullbacks of its class and applies `LineBundle.pull_comp`.
Diagnostic unfolds fall from 196,355 to 57 in the readable proof and
from 196,362 to 57 in the compact proof. The same method reduces
`Pic.pull_id` to 27 unfolds in both editions. The compact module also
contains one dependent theorem whose proof value changes.

This saves kernel work even though the sum of theorem expression nodes
grows from 96,784 to 98,169 in readable `LineBundles`. Replay allocations
fall from 48,536,185 to 16,831,054. In compact `ProjectiveSpace`, the
corresponding allocation counts are 95,404,175 and 60,412,300.

## Why an unedited file can get cheaper

We compiled both complete projects through `Main`, compared the two versions
within each edition and repeated every affected module's compilation
against its own imports. The [full results](projects.md) separate the
single graph readings from the paired runs. In each edition four source
edits changed compiled proofs in eight modules. The unchanged files account
for 287.77 million of the 319.48 million fewer replay allocations in the
readable edition and 118.52 million of the 153.51 million in the compact
edition. Those counts include work performed by the stock kernel.

One example is [the final simplification in DenseComplexPoints](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/General/Geometry/DenseComplexPoints.lean#L182-L184).
The source still calls `simp [pull_comp]`. In Lean 4.35.0, the simplifier
can [omit the proof for a definitional equality](https://github.com/leanprover/lean4/blob/eb6cafb7290e8bd5f2937522d8d804f58f02bafc/src/Lean/Meta/Tactic/Simp/Rewrite.lean#L109-L130)
under the [default configuration](https://github.com/leanprover/lean4/blob/eb6cafb7290e8bd5f2937522d8d804f58f02bafc/src/Init/MetaTypes.lean#L355-L358).
The kernel must then check the conversion. In the original compiled value,
the reference reader found no direct use of `New.LineBundle.pull_comp`.
After the field proof replaced `rfl`, the new value refers to the theorem
directly. Its diagnostic unfolds fell from **206,983 to 2,717** as the
proof grew from 3,439 to 3,448 expression nodes.

The largest observed downstream drop was in
[`New.Variety.hasClassLaws_picClass`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaModuli/FamilyFromPoints.lean#L776-L814).
It went from 4,209,922 to 5,070 unfolds. Neither body contains a direct
reference to the four tracked names. The comparison isolates a change in
the imports and does not identify an individual rewrite step responsible
for the entire difference.

The [readable diagnostic run](../results/downstream/48963079973.json)
reproduced 1,017 entries per version and found 13 changed proofs. The
[compact run](../results/downstream/48963901234.json) reproduced 823
entries per version and found 15 changed proofs. **All 28 proof values
grew.** One compact proof, `exists_isPullbackVia`, used 415 more diagnostic
allocations out of nearly nine million and had an unchanged unfold count.
The performance guard operates on modules, with diagnostic rechecks outside
the timed process.

## Where the costs come from

In the readable file, [two pullback theorems](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/General/Geometry/LineBundles.lean#L618-L622)
each have a three-character proof. Checking `rfl` requires the kernel to
establish equality by conversion. The diagnostic recheck of
`New.LineBundle.pull_comp` counted **196,300 unfolds**. The
[automatic replacement](../bench/geometry/grh-ext.diff) applies an existing
extensionality theorem, proves equality of the fields separately and leaves
382 unfolds. Its proof term is longer.

The [four supplied pullback proofs](../bench/geometry/grh-pullbacks.diff)
use the preimage and composition laws directly. They also take a representative
of each Picard class and reuse the corresponding line bundle theorem. In the
compact file this cuts the diagnostic count for `Pic.pull_comp` from
196,362 to 74. Each proof retains its original axiom allowance.

The other expensive step occurs at
[compact line 224](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/Geometry/ProjectiveSpace.lean#L224-L233).
The original proof constructs a point and transports a homogeneous-coordinate
predicate through a localization. The [selected term](../bench/geometry/section.lean.in)
names the evaluation and chart maps once. It proves the coordinate equality
separately before transporting the predicate. The unfolding count drops from
687,980 to 8,343. Two [other terms](../results/geometry/grh-compact-geometry.json)
passed the mathematical checks but had higher replay allocations.

The [combined trial](../bench/geometry/grh-compact-combined.diff) changes
five source bodies. The compiled body of the dependent theorem
`LineBundle.exists_picClass_eq_pull_hyperplane` also changes. ProofSpeed
checks **all 145 declarations**, including that sixth proof. The file grows
from 299 to 337 lines and loses just seven theorem expression nodes, while
replay allocations fall from 95,404,175 to 31,648,588.

## Fresh-process trials

All times below are medians in seconds, original → trial. The module's kernel
time is part of the Lean replay process. Lean4Lean checks the module with
imports available. Nanoda checks an exported closure that includes imported
dependencies. Each link includes the individual readings, order and peaks.
See [all metrics](results.md) for export, memory and frontend costs.

| Edition and method | Pairs | Lean kernel | Lean process | Lean4Lean | Nanoda | Outcome |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [Readable, automatic fields and quotients](../results/geometry/grh-lift.json) | 5 | 4.02 → 1.41 | 5.73 → 3.13 | 4.72 → 4.36 | 45.83 → 44.80 | Accepted |
| [Compact, automatic fields and quotients](../results/geometry/grh-compact-lift.json) | 5 | 9.56 → 5.98 | 11.52 → 7.83 | 6.44 → 6.21 | 66.29 → 65.49 | Accepted |
| [Readable, automatic fields](../results/geometry/grh-ext.json) | 3 | 4.57 → 3.03 | 6.46 → 4.94 | 4.98 → 4.83 | 57.52 → 60.61 | Withheld |
| [Compact, automatic fields](../results/geometry/grh-compact-ext.json) | 3 | 8.76 → 8.63 | 10.50 → 10.54 | 6.35 → 6.30 | 63.78 → 65.48 | Original retained |
| [Readable, supplied pullbacks](../results/geometry/grh-pullbacks.json) | 3 | 5.24 → 2.17 | 8.19 → 5.12 | 10.12 → 9.77 | 62.89 → 61.22 | Accepted |
| [Compact, supplied pullbacks](../results/geometry/grh-compact-pullbacks.json) | 3 | 7.81 → 5.25 | 9.49 → 6.93 | 6.07 → 5.72 | 51.73 → 51.10 | Accepted |
| [Compact, supplied coordinates](../results/geometry/grh-compact-geometry.json) | 3 | 8.85 → 5.94 | 10.70 → 7.84 | 6.51 → 6.44 | 63.41 → 65.71 | Withheld |
| [Compact, supplied combination](../results/geometry/grh-compact-combined.json) | 5 | 7.84 → 2.55 | 10.56 → 5.21 | 9.61 → 9.54 | 64.01 → 57.32 | Accepted |

The automatic combination saved 45.4% of whole Lean process time in
the readable module and 32.0% in the compact module. Median export times
increased by 0.07% and 0.98%, respectively. The full table includes
small RSS increases, such as 0.05 MiB in the compact Lean process.

![Compact GRH ProjectiveSpace with five supplied terms. Lean kernel replay went from 7.84 to 2.55 seconds.](geometry.svg)

The combined trial with supplied proofs reduces median kernel time by 67.5% and whole Lean replay
time by 50.6%. Median Lean peak RSS falls from 7,061.68 to 6,838.65 MiB.
Nanoda checks 49,247 declarations in the resulting closure. Lean4Lean reports
143 kernel additions. Their counts reflect different scopes.

The compact automatic fields trial gained just 1.6% in kernel time, below
the 5% threshold. Nanoda took longer in every pair for readable automatic
fields and compact coordinates alone, with median increases of 5.4% and
3.6%. These variants passed the early median rule but are withheld by the
[stricter release guard](measurements.md). The combination was measured
independently. Its paired results passed. All GRH experiments are
development results. Individual module savings do not establish a speedup
for the whole mathematical project.

## Use a checked package

Choose one archive from the [release](https://github.com/nazeeh111/ProofSpeed/releases).
Use a fresh directory for each alternative. Several packages define the
same modules and must not share a Lean search path. The [whole-project check](project-checks.md) uses separate compiled trees.
The archives contain ordinary Lean sources, a pinned Lake manifest, local imports, a declaration
map, a diff, a consumer and rollback data. They depend on the pinned
external packages. They contain no built Mathlib cache.

The complete readable build falls back to the
[pinned upstream source](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207/grh).
Lean4Lean [timed out on both versions](projects.md#separate-workers-for-the-high-memory-module)
of `PeriodCoefficients` in every round. The readable geometry packages
remain available under their separate module checks.

### Import the complete compact edition

`grh-compact-full.tar.gz` contains the automatic rewrite and all 794
local modules reachable from `Main`. Use Lean 4.35.0. The build can take
hours and needs space for Mathlib. Verify the release checksums before
extracting it.

```sh
mkdir -p .work/grh-complete
tar -xzf grh-compact-full.tar.gz -C .work/grh-complete
(
  cd .work/grh-complete/ProofSpeed
  lake exe cache get
  lake build
  lake env lean proofspeed/Check.lean
)
```

To import the results from another project with the same pins, add a
local Lake dependency named `GRH` on the extracted `ProofSpeed` directory
and write `import Main`. The [consumer](../bench/bundles.py) checks the
types of the five public results and prints their axioms. The unrelated
upstream challenge template is excluded because it contains an admission.

To verify the entire archive against a separately fetched original, use the
[Lean 4.35.0 probe](cli.md#toolchain-and-project-limits) and start at the
ProofSpeed repository root. The verifier imports `Main` itself. Pass it the
rest of the consumer and the complete declaration map.

```sh
python3 bench/fetch.py grh-compact .work/reference --lean 4.35.0
original=.work/reference/grh-compact
library=.work/grh-complete/ProofSpeed
(cd "$original" && lake exe cache get)
sed '1d' "$library/proofspeed/Check.lean" > .work/CompleteClient.lean
bin/proofspeed verify-tree "$original" Main "$library" \
  --check .work/CompleteClient.lean --map "$library/proofspeed/declarations.json" \
  --timeout 18000 --json .work/verified-grh.json
```

This checks both compiled local graphs and sends the rewritten five-root
closure to Nanoda. The [complete measurements](projects.md) give the
individual checker scopes. To reverse the edits, run
`bin/proofspeed rollback "$library"` on a disposable copy and rebuild it.

### Import a geometry module

For a smaller build, choose an automatic `-lift` or supplied `-pullbacks`
archive from either edition, or the compact `-combined` archive. These
packages include local dependencies of the selected module.

```sh
mkdir -p .work/grh-example
tar -xzf grh-compact-combined.tar.gz -C .work/grh-example
cd .work/grh-example/ProofSpeed
lake exe cache get
lake build
lake env lean proofspeed/Check.lean
```

In another project with the same pins, use a local Lake dependency on this
directory, named `GRH`, and `import Lib.General.Geometry.ProjectiveSpace`.
For readable packages, import `Lib.General.Geometry.LineBundles`. The actual
unmodified clients are respectively `TensorPowers` and `ProjectiveSpace`.
The [import receipts](../results/imports/) bind the client source, the
archive digest and the result of comparing every client declaration and
proof body with the upstream build. A separate [standalone test](../results/install/)
starts from the archive alone with no upstream checkout or installed package
cache. It runs the three Lake commands above, imports the result as a path
dependency in a new client, and checks the printed axioms against the map.

## Reproduce a transformation

From the ProofSpeed source root, follow the [4.35.0 probe and Lean4Lean setup](cli.md#toolchain-and-project-limits).
Use a new checkout for the experiment. The following commands fetch the
locked compact project and run the five supplied terms through the same
compiler and performance gate. Budget substantial memory, disk and time for
Mathlib and the independent checkers.

```sh
python3 bench/fetch.py grh-compact .work/grh-source --lean 4.35.0
(cd .work/grh-source/grh-compact && lake exe cache get)
python3 bench/geometry/pullbacks.py .work/grh-source/grh-compact .work/combined combined
```

To reproduce the automatic field experiment, fetch the readable edition and
select only the `ext` pass. No theorem name or proof hint is supplied to the
optimizer. This example can emit the original if a checker slows down.

```sh
python3 bench/fetch.py grh .work/grh-readable --lean 4.35.0
(cd .work/grh-readable/grh && lake exe cache get)
bin/proofspeed compile .work/grh-readable/grh Lib.General.Geometry.LineBundles \
  --pass ext --engine lean4lean --engine leanchecker --engine nanoda \
  --timeout 5400 --repeat 3 --out .work/automatic
```

To run both passes, use the following command. The benchmark script adds
the same downstream consumer and runs five pairs.

```sh
bin/proofspeed compile .work/grh-readable/grh Lib.General.Geometry.LineBundles \
  --pass ext --pass lift --engine lean4lean --engine leanchecker --engine nanoda \
  --timeout 5400 --repeat 5 --out .work/auto-lift
python3 bench/geometry/pullbacks.py .work/grh-readable/grh .work/fields-and-quotients lift
```

The selected diff can also be
applied to a disposable upstream checkout with `git apply`. The public
source packages include notice text. For automatic trials the packager
adds the notice after timing, compares both resulting modules structurally
and requires the exact measured candidate export digest.

To check a freshly extracted release archive against upstream, leave its
directory unbuilt. The [verifier](../bench/geometry/rebuild.py) uses the
trusted checkout's external package store, independently rebuilds each
local source and recompiles an unedited direct importer.

```sh
mkdir -p .work/fresh
tar -xzf grh-compact-combined.tar.gz -C .work/fresh
python3 bench/geometry/rebuild.py grh-compact-combined .work/grh-source/grh-compact \
  .work/rechecked --package .work/fresh/ProofSpeed
```

The [receipt directory](../results/packages/) includes the earlier
withheld builds for audit. The release manifest identifies which archives
were actually shipped. Command-line reproduction can choose the original if current
measurements fail. Release verification checks the recorded decision and
rebuilds the published proofs without trying to repeat the same wall times.

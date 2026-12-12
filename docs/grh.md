# Checking the two GRH editions

ProofSpeed targets specific expensive modules in the
[pinned GRH repository](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207).
Both editions use Lean 4.35.0 and [Mathlib at 56a00585](https://github.com/leanprover-community/mathlib4/commit/56a005855ea17e0b0958f73ec801ae140b0a1679).
The readable project puts the pullback laws in `Lib.General.Geometry.LineBundles`.
The compact project puts them in `Lib.General.Geometry.ProjectiveSpace`.
Each rewrite is measured against its own unmodified edition. Never subtract
rows from different experiments to estimate a gain.

## What changed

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
| [Readable, automatic fields](../results/geometry/grh-ext.json) | 3 | 4.57 → 3.03 | 6.46 → 4.94 | 4.98 → 4.83 | 57.52 → 60.61 | Withheld |
| [Compact, automatic fields](../results/geometry/grh-compact-ext.json) | 3 | 8.76 → 8.63 | 10.50 → 10.54 | 6.35 → 6.30 | 63.78 → 65.48 | Original retained |
| [Readable, supplied pullbacks](../results/geometry/grh-pullbacks.json) | 3 | 5.24 → 2.17 | 8.19 → 5.12 | 10.12 → 9.77 | 62.89 → 61.22 | Accepted |
| [Compact, supplied pullbacks](../results/geometry/grh-compact-pullbacks.json) | 3 | 7.81 → 5.25 | 9.49 → 6.93 | 6.07 → 5.72 | 51.73 → 51.10 | Accepted |
| [Compact, supplied coordinates](../results/geometry/grh-compact-geometry.json) | 3 | 8.85 → 5.94 | 10.70 → 7.84 | 6.51 → 6.44 | 63.41 → 65.71 | Withheld |
| [Compact, supplied combination](../results/geometry/grh-compact-combined.json) | 5 | 7.84 → 2.55 | 10.56 → 5.21 | 9.61 → 9.54 | 64.01 → 57.32 | Accepted |

The combined trial reduces median kernel time by 67.5% and whole Lean replay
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
same modules and must not share a Lean search path. The archives contain
ordinary Lean sources, a pinned Lake manifest, local imports, a declaration
map, a diff, a consumer and rollback data. They depend on the pinned
external packages. They contain no built Mathlib cache.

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
proof body with the upstream build.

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

For the exact benchmark consumer use `python3 bench/geometry/pullbacks.py
.work/grh-readable/grh .work/fields ext`. The selected diff can also be
applied to a disposable upstream checkout with `git apply`. The public
source packages include notice text. For automatic trials the packager
adds the notice after timing, compares both resulting modules structurally
and requires the exact original export digest for the selected proof.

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

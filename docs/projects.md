# Complete GRH builds

Each row refers to a separately built version of the pinned project. Follow
the links to the process readings and the per-module replay data. A dash
means no verified reading for that scope. The [module trials](grh.md)
determine which rewrites pass the performance guard. These full builds
test integration and show where time goes.

- **Lift** uses the two automatic passes for structure fields and quotients.
- **Pullbacks** uses four supplied proofs.
- **Combined** uses the four supplied proofs and one coordinate proof.

## Build coverage

The two editions start at the same upstream commit. Within an edition,
each alternative reuses only the checkpoint before the edited module and
all its transitive importers. The remaining files are built through
`Main`. A new Lean file imports it, checks all five proof terms against
their named propositions and prints their axioms. Each source link below
identifies its build and parent checkpoint.

| Build | Local modules | Reused | Newly built | Physical lines | Axioms across the five roots |
| --- | ---: | ---: | ---: | ---: | --- |
| [Readable · original](../results/downstream/48951708709.json) | 803 | 519 | 284 | 477,124 | Classical.choice, Quot.sound, propext |
| [Readable · lift](../results/downstream/48955618747.json) | 803 | 519 | 284 | 477,130 | Classical.choice, Quot.sound, propext |
| [Readable · pullbacks](../results/downstream/48951713929.json) | 803 | 519 | 284 | 477,138 | Classical.choice, Quot.sound, propext |
| [Compact · original](../results/downstream/48956654754.json) | 794 | 675 | 119 | 112,827 | Classical.choice, Quot.sound, propext |
| [Compact · combined](../results/downstream/48956666481.json) | 794 | 675 | 119 | 112,865 | Classical.choice, Quot.sound, propext |
| [Compact · lift](../results/downstream/48956660623.json) | 794 | 675 | 119 | 112,837 | Classical.choice, Quot.sound, propext |

## Interface comparison

The [comparator](../bench/interfaces.py) opens both compiled versions of
each local module, compares its public and complete tables and inventories
changed theorem values. For each affected module it replays both versions
against the original parents with the per-declaration axiom check. See
[the contract](contract.md#comparing-complete-builds) for the scope.

| Comparison | Modules compared | Declarations | Changed proofs | Modules with changes |
| --- | ---: | ---: | ---: | ---: |
| [Readable · lift](../results/downstream/48959959358.json) | 803 | 64,741 | 13 | 8 |
| [Readable · pullbacks](../results/downstream/48955910290.json) | 803 | 64,741 | 13 | 8 |
| [Compact · combined](../results/downstream/48960550145.json) | 794 | 52,272 | 16 | 8 |
| [Compact · lift](../results/downstream/48960552874.json) | 794 | 52,272 | 15 | 8 |

## Declaration maps and complete libraries

The [archive builder](../bench/bundles.py) checks each module-qualified
entry, including generated names. The proof-node counts sum expression
objects within each theorem value, including internal helpers. Total value
nodes also include definitions and compiler-only entries. Repeated names
in sibling modules are counted separately. These measurements and physical
source lengths answer different questions. The
[map archive](project-checks.md#inspect-the-maps-without-building-lean)
contains these inventories independently of the source distribution.

| Comparison | Theorems | Original → trial proof nodes | Original → trial value nodes | Fewer axioms¹ | Full library |
| --- | ---: | ---: | ---: | ---: | --- |
| [Readable · lift](../results/downstream/48965626689.json) | 54,308 | 88,749,503 → 88,752,337 | 93,474,569 → 93,477,403 | 0 | Withheld. Lean4Lean did not complete all pairs for Lib.PadicComparison.Primitive.PeriodCoefficients |
| [Readable · pullbacks](../results/downstream/48972206047.json) | 54,308 | 88,749,503 → 88,751,709 | 93,474,569 → 93,476,775 | 0 | Module only |
| [Compact · combined](../results/downstream/48972218920.json) | 43,426 | 89,870,075 → 89,871,320 | 96,856,964 → 96,858,209 | 0 | Module only |
| [Compact · lift](../results/downstream/48965626960.json) | 43,426 | 89,870,075 → 89,872,854 | 96,856,964 → 96,859,743 | 0 | [Checked](../results/full-libraries/grh-compact.json) |

¹ Count of local entries with a strict decrease in the transitive axiom
set. An increase fails the contract. Runtime-only entries have no axiom
claim. Each approved complete archive also requires a [cold installation,
new client and independent replay](project-checks.md#assemble-a-complete-lake-library)
and the stock, Nanoda, export and Lean4Lean [paired slowdown checks](../bench/SPLIT.md#complete-library-follow-up).
The separate module packages retain their own paired decisions.

## Four pairs on the same host

Each row compares the original with one rewrite. Eight fresh, sequential
Lean processes alternated the leading version in each pair. The two versions
use their own fixed local objects and share the external package cache.
There was no discarded warm-up. The table shows medians. The last column
counts pairs with a lower whole-process time. Check the individual readings
before interpreting a difference of a few percent.

| Comparison | All local kernel calls | Kernel in changed modules | Lean process | Peak RSS | Faster processes |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Readable · lift](../results/downstream/48963086268.json) | 1,364.86 → 1,315.49 s | 86.27 → 43.92 s | 1,495.13 → 1,431.01 s | 9,879.17 → 9,096.81 MiB | 4 / 4 |
| [Readable · pullbacks](../results/downstream/48963073286.json) | 956.30 → 929.60 s | 61.94 → 30.76 s | 1,049.38 → 1,019.02 s | 9,964.38 → 9,135.93 MiB | 3 / 4 |
| [Compact · combined](../results/downstream/48963482312.json) | 1,199.83 → 1,163.32 s | 41.39 → 22.50 s | 1,360.91 → 1,323.44 s | 10,085.05 → 10,099.56 MiB | 4 / 4 |
| [Compact · lift](../results/downstream/48963905323.json) | 1,293.14 → 1,295.95 s | 45.10 → 27.71 s | 1,466.32 → 1,471.03 s | 10,025.13 → 10,036.90 MiB | 3 / 4 |

Negative changes mean faster checks. The summary compares the two medians.
The other columns show each pair’s change from its own original, in order.

| Comparison | Kernel medians | Kernel pairs | Process medians | Process pairs |
| --- | ---: | ---: | ---: | ---: |
| [Readable · lift](../results/downstream/48963086268.json) | −3.62% | −2.16%, −2.95%, −2.89%, −5.83% | −4.29% | −3.65%, −2.92%, −2.85%, −5.63% |
| [Readable · pullbacks](../results/downstream/48963073286.json) | −2.79% | −11.39%, −3.11%, +8.29%, −1.49% | −2.89% | −11.54%, −2.82%, +6.76%, −1.33% |
| [Compact · combined](../results/downstream/48963482312.json) | −3.04% | −1.38%, −2.87%, −2.44%, −3.21% | −2.75% | −2.19%, −2.61%, −2.55%, −2.90% |
| [Compact · lift](../results/downstream/48963905323.json) | +0.22% | −1.69%, −1.21%, −1.20%, +1.79% | +0.32% | −3.45%, −1.23%, −1.04%, +1.72% |

The changed-module time in the first table is a subtotal. It includes every module with a
changed proof body, as identified by the interface comparison before
these paired runs. The full graph also includes all other local modules.
Each process records the count of allocations for the entire graph and
a digest of every module's allocation count in replay order. This is a
follow-up experiment on selected proofs. It does not redetermine which
modules the compiler accepts. [Reproduction instructions](project-checks.md#alternate-two-complete-graphs-on-one-host).

- Readable · lift. Allocation counts matched the separate graph run in 8 of 8 processes.
- Readable · pullbacks. Allocation counts matched the separate graph run in 8 of 8 processes.
- Compact · combined. Allocation counts matched the separate graph run in 8 of 8 processes.
- Compact · lift. Allocation counts matched the separate graph run in 8 of 8 processes.

## Three independent checker pairs

Each row uses one runner and three fresh pairs. Original leads in pairs
one and three. Each version is exported anew and checked with single-threaded
Nanoda. The five-root declaration counts, axioms and uncompressed SHA-256
must match the separate reference for that build. We verify the digest
outside the process timers. The rows give median process times and median
peak RSS. These runs use different machines from the stock graph pairs.

| Comparison | Export seconds | Export MiB | Nanoda seconds | Nanoda MiB | Faster Nanoda checks |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Readable · lift](../results/downstream/48965066330.json) | 277.57 → 276.53 | 12,304.18 → 12,303.52 | 1,792.68 → 1,777.34 | 5,731.78 → 5,731.89 | 2 / 3 |
| [Readable · pullbacks](../results/downstream/48965143185.json) | 220.50 → 214.46 | 12,237.40 → 12,182.16 | 1,517.61 → 1,506.29 | 5,731.81 → 5,731.87 | 1 / 3 |
| [Compact · combined](../results/downstream/48965143144.json) | 306.33 → 309.05 | 13,081.86 → 13,031.19 | 2,009.77 → 2,016.55 | 7,036.50 → 7,036.59 | 1 / 3 |
| [Compact · lift](../results/downstream/48965066836.json) | 316.03 → 315.31 | 13,069.30 → 13,044.86 | 2,040.34 → 2,037.96 | 7,036.56 → 7,045.66 | 2 / 3 |

Negative changes mean faster checks. The summary compares the two medians.
The other columns show each pair’s change from its own original, in order.

| Comparison | Export medians | Export pairs | Nanoda medians | Nanoda pairs |
| --- | ---: | ---: | ---: | ---: |
| [Readable · lift](../results/downstream/48965066330.json) | −0.37% | −7.96%, −2.51%, +4.00% | −0.86% | +0.71%, −1.78%, −0.14% |
| [Readable · pullbacks](../results/downstream/48965143185.json) | −2.74% | −1.45%, +1.89%, −2.74% | −0.75% | +2.42%, −2.90%, +1.36% |
| [Compact · combined](../results/downstream/48965143144.json) | +0.89% | +2.29%, +0.89%, +1.60% | +0.34% | −0.11%, +0.34%, +0.11% |
| [Compact · lift](../results/downstream/48965066836.json) | −0.23% | −2.00%, −3.04%, +4.77% | −0.12% | +0.47%, −4.13%, −0.12% |

## Matched Lean4Lean checks

Each round includes a new process for every reported module on each side.
The two versions of one module ran consecutively on the same worker.
The table gives medians of three rounds. Each time is the sum of process durations, including startup and
reloading imports. The peak is the maximum RSS of a single process in a
round. For the changed-module subtotal we use the same eight modules as
the [stock comparison](#four-pairs-on-the-same-host). See the
[follow-up protocol](../bench/SPLIT.md#matched-lean4lean-follow-up-for-complete-packages).

| Comparison | Processes per round and side | Process sum | Changed modules | Largest peak RSS |
| --- | ---: | ---: | ---: | ---: |
| [Readable · lift](../results/downstream/49012683659.json) (incomplete) | 802 | 7,189.03 → 7,146.15 s | 107.92 → 94.08 s | 7,231.66 → 7,248.71 MiB |
| [Compact · lift](../results/downstream/48980039588.json) | 794 | 6,423.47 → 6,383.69 s | 65.55 → 59.87 s | 7,493.60 → 7,506.11 MiB |

Negative changes mean faster checks. The summary compares the two medians.
The other columns show each pair’s change from its own original, in order.

| Comparison | Total medians | Total pairs | Subtotal medians | Subtotal pairs |
| --- | ---: | ---: | ---: | ---: |
| [Readable · lift](../results/downstream/49012683659.json) (incomplete) | −0.60% | −0.29%, −0.65%, −0.69% | −12.83% | −12.83%, −12.34%, −12.67% |
| [Compact · lift](../results/downstream/48980039588.json) | −0.62% | −0.31%, −0.62%, −0.59% | −8.67% | −9.46%, −8.67%, −8.66% |

### Separate workers for the high-memory module

[Readable · lift](../results/downstream/49012683659.json) assigned each round of `Lib.PadicComparison.Primitive.PeriodCoefficients` to its own machine. Both versions ran on that machine in the scheduled order.

The sum excludes the entire module on both sides because at least one check stopped. These partial results cannot approve a complete library.

| Round | Build | Result | Process time | Peak RSS |
| ---: | --- | --- | ---: | ---: |
| 1 | original | timeout | 9,600.02 s | 14,310.77 MiB |
| 1 | rewrite | timeout | 9,602.52 s | 14,566.52 MiB |
| 2 | rewrite | timeout | 9,605.11 s | 14,312.18 MiB |
| 2 | original | timeout | 9,602.59 s | 14,564.16 MiB |
| 3 | original | timeout | 9,602.59 s | 14,696.44 MiB |
| 3 | rewrite | timeout | 9,602.58 s | 14,789.27 MiB |

## Single observations on separate runners

Each process starts with a built project. The Lean graph probe reads local
objects, loads external imports once and replays every local module, then
audits dependencies. The kernel column sums only the replay calls within
that process. Its process column includes the additional work.

The single-invocation Lean4Lean attempts ended before they reported a
complete list of modules and declaration additions. The dashes indicate
missing results. The [independent checks](project-checks.md#measure-fresh-processes)
also use a second protocol with one fresh invocation per module. The
process sums from that protocol are reported separately.

Local counts include independently compiled copies of the same theorem.
The copies column counts additional stock kernel checks in a throwaway
environment. These are already included in the kernel time.

| Build | Local entries | Copies | Lean kernel | Lean graph process | Lean4Lean process |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Readable · original](../results/downstream/48956984652.json) | 64,741 | 285 | 1,123.76 s | 1,268.67 s · 9,734 MiB | — |
| [Readable · lift](../results/downstream/48959947648.json) | 64,741 | 285 | 948.30 s | 1,052.16 s · 9,088 MiB | — |
| [Readable · pullbacks](../results/downstream/48956989280.json) | 64,741 | 285 | 1,072.46 s | 1,181.56 s · 9,096 MiB | — |
| [Compact · original](../results/downstream/48960677717.json) | 52,272 | 468 | 1,243.53 s | 1,416.96 s · 9,976 MiB | — |
| [Compact · combined](../results/downstream/48960681275.json) | 52,272 | 468 | 1,182.29 s | 1,353.63 s · 9,984 MiB | — |
| [Compact · lift](../results/downstream/48960674614.json) | 52,272 | 468 | 1,511.84 s | 1,739.28 s · 9,923 MiB | — |

The next two processes work on all declarations required for the five
public results, including reachable dependencies in Mathlib. The checked
export must contain those roots, have only allowed axioms, and match
Nanoda's declaration count and printed axioms with zero printer errors.
The JSON includes the SHA-256 of the uncompressed export. The multi-gigabyte
files can be regenerated using [the reproduction steps](project-checks.md).

| Build | Export bytes | Export process | Nanoda declarations | Nanoda process |
| --- | ---: | ---: | ---: | ---: |
| [Readable · original](../results/downstream/48955913224.json) | 4,486,595,522 | 227.80 s · 12,376 MiB | 222,117 | 1,598.02 s · 5,732 MiB |
| [Readable · lift](../results/downstream/48959953730.json) | 4,486,718,478 | 225.84 s · 12,375 MiB | 222,120 | 1,431.25 s · 5,732 MiB |
| [Readable · pullbacks](../results/downstream/48955838938.json) | 4,486,699,108 | 227.59 s · 12,382 MiB | 222,121 | 1,509.07 s · 5,732 MiB |
| [Compact · original](../results/downstream/48960551276.json) | 5,173,283,067 | 294.72 s · 13,073 MiB | 209,639 | 1,886.78 s · 7,037 MiB |
| [Compact · combined](../results/downstream/48959216432.json) | 5,173,338,692 | 356.71 s · 12,980 MiB | 209,641 | 2,117.96 s · 7,037 MiB |
| [Compact · lift](../results/downstream/48960484572.json) | 5,173,400,764 | 323.40 s · 12,971 MiB | 209,640 | 2,003.35 s · 7,046 MiB |

## A fresh Lean4Lean invocation for each local module

Each individual process had to report the exact module and declaration
count from the stock replay. The runners checked disjoint lists. The time
column adds process times across all runners, including repeated startup
and import costs. It does not measure elapsed time on a single machine.
The memory figure is the largest single-process peak. The totals include all
local declarations irrespective of five-root reachability. See
[how the partition works](project-checks.md#measure-fresh-processes).

| Build | Workers | Processes | Declarations added | Sum of process times | Largest peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Compact · original](../results/downstream/48970688867.json) | 2 | 794 | 51,751 | 4,357.66 s | 7,623.45 MiB |
| [Compact · combined](../results/downstream/48970687235.json) | 2 | 794 | 51,751 | 4,898.79 s | 7,627.16 MiB |
| [Compact · lift](../results/downstream/48970686313.json) | 2 | 794 | 51,751 | 5,878.20 s | 7,627.73 MiB |

## How much work changed downstream?

These counters come from the single stock graph replays linked below.
Each cell shows the original and rewritten counts in millions of kernel
allocations. The three groups partition the graph. The first contains
the one module edited in source. The second contains unchanged files with
different compiled proofs. The last contains all other local modules.

| Build | Edited module | Changed importers | Other modules | Total |
| --- | ---: | ---: | ---: | ---: |
| [Readable · lift](../results/downstream/48959947648.json) | 48.54 → 16.83 | 663.79 → 376.02 | 10,207.85 → 10,207.85 | 10,920.18 → 10,600.70 |
| [Readable · pullbacks](../results/downstream/48956989280.json) | 48.54 → 19.92 | 663.79 → 376.02 | 10,207.85 → 10,207.85 | 10,920.18 → 10,603.79 |
| [Compact · combined](../results/downstream/48960681275.json) | 95.40 → 31.65 | 320.20 → 201.68 | 11,729.43 → 11,729.43 | 12,145.03 → 11,962.76 |
| [Compact · lift](../results/downstream/48960674614.json) | 95.40 → 60.41 | 320.20 → 201.68 | 11,729.43 → 11,729.43 | 12,145.03 → 11,991.52 |

### Changes by module

Each number is the difference in measured allocations, rewrite minus
original. A negative number means less replay work. The lists include
every module with a changed proof or allocation count, even if it regressed.

#### Readable · lift

| Module | Changed proofs | Allocation change |
| --- | ---: | ---: |
| `Lib.Shimura.ThetaModuli.FamilyFromPoints` | 3 | -191,990,251 |
| `Lib.Shimura.Deformation.TangentBound` | 1 | -39,088,982 |
| `Lib.General.Geometry.LineBundles` | 4 | -31,705,131 |
| `Lib.Shimura.ThetaModuli.ThetaFamilyRigidity` | 1 | -29,183,179 |
| `Lib.General.Geometry.DenseComplexPoints` | 1 | -8,263,760 |
| `Lib.Shimura.IntegralModel.UniversalFamily` | 1 | -8,010,335 |
| `Lib.Shimura.ArcExtension` | 1 | -7,993,022 |
| `Lib.Shimura.ThetaGroup` | 1 | -3,243,081 |

#### Readable · pullbacks

| Module | Changed proofs | Allocation change |
| --- | ---: | ---: |
| `Lib.Shimura.ThetaModuli.FamilyFromPoints` | 3 | -191,990,251 |
| `Lib.Shimura.Deformation.TangentBound` | 1 | -39,088,982 |
| `Lib.Shimura.ThetaModuli.ThetaFamilyRigidity` | 1 | -29,183,179 |
| `Lib.General.Geometry.LineBundles` | 4 | -28,612,833 |
| `Lib.General.Geometry.DenseComplexPoints` | 1 | -8,263,760 |
| `Lib.Shimura.IntegralModel.UniversalFamily` | 1 | -8,010,335 |
| `Lib.Shimura.ArcExtension` | 1 | -7,993,022 |
| `Lib.Shimura.ThetaGroup` | 1 | -3,243,081 |

#### Compact · combined

| Module | Changed proofs | Allocation change |
| --- | ---: | ---: |
| `Lib.Shimura.Uniformisation.LiftedIsogenies` | 2 | -63,795,651 |
| `Lib.General.Geometry.ProjectiveSpace` | 6 | -63,755,587 |
| `Lib.Shimura.ThetaModuli.FamilyFromPoints` | 1 | -16,008,207 |
| `Lib.General.Geometry.SeparatingPoints` | 1 | -8,278,392 |
| `Lib.Shimura.ThetaGroup.ComplexComparison` | 1 | -8,002,041 |
| `Lib.Shimura.ThetaGroup.ThetaStructure` | 1 | -7,996,612 |
| `Lib.Shimura.IntegralModel.UniversalPoints` | 1 | -7,986,587 |
| `Lib.Shimura.ThetaGroup.SectionLifts` | 3 | -6,447,960 |

#### Compact · lift

| Module | Changed proofs | Allocation change |
| --- | ---: | ---: |
| `Lib.Shimura.Uniformisation.LiftedIsogenies` | 2 | -63,795,651 |
| `Lib.General.Geometry.ProjectiveSpace` | 5 | -34,991,875 |
| `Lib.Shimura.ThetaModuli.FamilyFromPoints` | 1 | -16,008,207 |
| `Lib.General.Geometry.SeparatingPoints` | 1 | -8,278,392 |
| `Lib.Shimura.ThetaGroup.ComplexComparison` | 1 | -8,002,041 |
| `Lib.Shimura.ThetaGroup.ThetaStructure` | 1 | -7,996,612 |
| `Lib.Shimura.IntegralModel.UniversalPoints` | 1 | -7,986,587 |
| `Lib.Shimura.ThetaGroup.SectionLifts` | 3 | -6,447,960 |


## Reductions in the affected proofs

We recompiled every module with a proof difference against its own
prebuilt imports and checked every declaration against the corresponding
stored build. The following diagnostic rechecks count unfolds outside
the timed runs. Their cost is separate from stock replay. Each source
link for an unchanged client points to the upstream declaration. A
link in the heading gives the raw diagnostics, including the four most
frequently unfolded constants and the references to the tracked laws.

A direct reference means the name occurs in the proof value. It can
occur in an implicit argument. Absence does not exclude an indirect
dependency. The rightmost column lists newly referenced tracked laws.
See [how to reproduce](project-checks.md#inspect-proof-changes-in-unedited-clients).

### [Readable · lift](../results/downstream/48963079973.json)

| Changed proof | Value nodes | Unfolds | New direct references |
| --- | ---: | ---: | --- |
| [`New.Variety.hasClassLaws_picClass`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaModuli/FamilyFromPoints.lean#L776) | 11,443 → 11,897 | 4,209,922 → 5,070 | — |
| [`New.Variety.isLinear_and_pairing_eq_of_reduction`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/Deformation/TangentBound.lean#L270) | 18,489 → 18,517 | 1,517,357 → 438,712 | `New.LineBundle.pull_comp` |
| [`New.ThetaObject.HasSpanningCoords.eq_and_comp_toFamily_eq_of_hom`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaModuli/ThetaFamilyRigidity.lean#L589) | 7,637 → 7,668 | 1,108,759 → 444,842 | `New.LineBundle.pull_comp` |
| [`New.Variety.exists_thetaFamily_of_points`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaModuli/FamilyFromPoints.lean#L1022) | 28,931 → 29,268 | 637,576 → 246,686 | `New.LineBundle.pull_comp` |
| [`New.IsSeparatingFamily.exists_map_of_coords`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/General/Geometry/DenseComplexPoints.lean#L157) | 3,439 → 3,448 | 206,983 → 2,717 | `New.LineBundle.pull_comp` |
| [`New.Variety.exists_maps_of_riemann_relation`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaModuli/FamilyFromPoints.lean#L640) | 10,048 → 10,111 | 201,388 → 3,230 | — |
| [`New.ThetaFamily.IsPointOf.eq_iff`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/IntegralModel/UniversalFamily.lean#L798) | 21,506 → 21,571 | 205,676 → 12,169 | `New.LineBundle.pull_id` |
| [`New.Variety.exists_sections_of_translation_stable`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ArcExtension.lean#L282) | 23,739 → 23,761 | 210,803 → 18,333 | `New.LineBundle.pull_id` |
| `New.Pic.pull_comp` | 223 → 568 | 196,355 → 57 | `New.LineBundle.pull_comp` |
| `New.LineBundle.pull_comp` | 53 → 580 | 196,300 → 382 | — |
| `New.Pic.pull_id` | 146 → 335 | 192,511 → 27 | `New.LineBundle.pull_id` |
| `New.LineBundle.pull_id` | 30 → 354 | 192,491 → 98 | — |
| [`New.Variety.IsSectionLift.comp`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaGroup.lean#L241) | 22,987 → 23,427 | 113,563 → 33,925 | `New.LineBundle.pull_comp`, `New.LineBundle.pull_id` |

### [Readable · pullbacks](../results/downstream/48972206047.json)

| Changed proof | Value nodes | Unfolds | New direct references |
| --- | ---: | ---: | --- |
| [`New.Variety.hasClassLaws_picClass`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaModuli/FamilyFromPoints.lean#L776) | 11,443 → 11,897 | 4,209,922 → 5,070 | — |
| [`New.Variety.isLinear_and_pairing_eq_of_reduction`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/Deformation/TangentBound.lean#L270) | 18,489 → 18,517 | 1,517,357 → 438,712 | `New.LineBundle.pull_comp` |
| [`New.ThetaObject.HasSpanningCoords.eq_and_comp_toFamily_eq_of_hom`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaModuli/ThetaFamilyRigidity.lean#L589) | 7,637 → 7,668 | 1,108,759 → 444,842 | `New.LineBundle.pull_comp` |
| [`New.Variety.exists_thetaFamily_of_points`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaModuli/FamilyFromPoints.lean#L1022) | 28,931 → 29,268 | 637,576 → 246,686 | `New.LineBundle.pull_comp` |
| [`New.IsSeparatingFamily.exists_map_of_coords`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/General/Geometry/DenseComplexPoints.lean#L157) | 3,439 → 3,448 | 206,983 → 2,717 | `New.LineBundle.pull_comp` |
| [`New.Variety.exists_maps_of_riemann_relation`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaModuli/FamilyFromPoints.lean#L640) | 10,048 → 10,111 | 201,388 → 3,230 | — |
| [`New.ThetaFamily.IsPointOf.eq_iff`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/IntegralModel/UniversalFamily.lean#L798) | 21,506 → 21,571 | 205,676 → 12,169 | `New.LineBundle.pull_id` |
| [`New.Variety.exists_sections_of_translation_stable`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ArcExtension.lean#L282) | 23,739 → 23,761 | 210,803 → 18,333 | `New.LineBundle.pull_id` |
| `New.Pic.pull_comp` | 223 → 448 | 196,355 → 74 | `New.LineBundle.pull_comp` |
| `New.LineBundle.pull_comp` | 53 → 269 | 196,300 → 103 | — |
| `New.Pic.pull_id` | 146 → 315 | 192,511 → 38 | `New.LineBundle.pull_id` |
| `New.LineBundle.pull_id` | 30 → 177 | 192,491 → 76,653 | — |
| [`New.Variety.IsSectionLift.comp`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Shimura/ThetaGroup.lean#L241) | 22,987 → 23,427 | 113,563 → 33,925 | `New.LineBundle.pull_comp`, `New.LineBundle.pull_id` |

### [Compact · combined](../results/downstream/48972218920.json)

| Changed proof | Value nodes | Unfolds | New direct references |
| --- | ---: | ---: | --- |
| [`isLinear_and_pairing_eq_of_reduction`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/Uniformisation/LiftedIsogenies.lean#L164) | 26,181 → 26,209 | 1,508,281 → 429,636 | `LineBundle.pull_comp` |
| `ProjSpace.exists_isHomogCoords` | 3,674 → 2,768 | 687,980 → 8,343 | — |
| [`ThetaObject.IsRigid.eq_of_hom`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/Uniformisation/LiftedIsogenies.lean#L137) | 6,513 → 6,551 | 1,097,748 → 433,852 | `LineBundle.pull_comp` |
| [`exists_thetaFamily_of_points`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaModuli/FamilyFromPoints.lean#L78) | 94,966 → 95,267 | 950,261 → 558,141 | `LineBundle.pull_comp` |
| [`IsSeparatingFamily.exists_map_of_coords`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/Geometry/SeparatingPoints.lean#L79) | 3,192 → 3,201 | 206,062 → 1,960 | `LineBundle.pull_comp` |
| [`exists_sections_of_translation_stable`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/ComplexComparison.lean#L69) | 26,126 → 26,138 | 207,035 → 14,562 | `LineBundle.pull_id` |
| [`IsTranslationLift.pow`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/ThetaStructure.lean#L19) | 1,443 → 1,466 | 433,444 → 239,034 | `LineBundle.pull_id` |
| [`ThetaFamily.IsPointOf.eq_iff`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/IntegralModel/UniversalPoints.lean#L196) | 38,556 → 38,612 | 245,090 → 51,615 | `LineBundle.pull_id` |
| `Pic.pull_comp` | 267 → 436 | 196,362 → 74 | `LineBundle.pull_comp` |
| `LineBundle.pull_comp` | 53 → 269 | 196,300 → 103 | — |
| `Pic.pull_id` | 185 → 303 | 192,533 → 38 | `LineBundle.pull_id` |
| `LineBundle.pull_id` | 30 → 177 | 192,491 → 76,653 | — |
| `LineBundle.exists_picClass_eq_pull_hyperplane` | 15,485 → 15,734 | 89,619 → 9,742 | `LineBundle.pull_comp` |
| [`IsSectionLift.comp`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/SectionLifts.lean#L171) | 28,370 → 28,997 | 114,043 → 34,446 | `LineBundle.pull_comp`, `LineBundle.pull_id` |
| [`locallyQuasiFinite_of_pull_picClass`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/SectionLifts.lean#L23) | 3,653 → 3,777 | 91,033 → 11,928 | `LineBundle.pull_comp` |
| [`exists_isPullbackVia`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/SectionLifts.lean#L134) | 21,110 → 21,144 | 209,200 → 209,200 | `LineBundle.pull_id` |

### [Compact · lift](../results/downstream/48963901234.json)

| Changed proof | Value nodes | Unfolds | New direct references |
| --- | ---: | ---: | --- |
| [`isLinear_and_pairing_eq_of_reduction`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/Uniformisation/LiftedIsogenies.lean#L164) | 26,181 → 26,209 | 1,508,281 → 429,636 | `LineBundle.pull_comp` |
| [`ThetaObject.IsRigid.eq_of_hom`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/Uniformisation/LiftedIsogenies.lean#L137) | 6,513 → 6,551 | 1,097,748 → 433,852 | `LineBundle.pull_comp` |
| [`exists_thetaFamily_of_points`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaModuli/FamilyFromPoints.lean#L78) | 94,966 → 95,267 | 950,261 → 558,141 | `LineBundle.pull_comp` |
| [`IsSeparatingFamily.exists_map_of_coords`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/Geometry/SeparatingPoints.lean#L79) | 3,192 → 3,201 | 206,062 → 1,960 | `LineBundle.pull_comp` |
| [`exists_sections_of_translation_stable`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/ComplexComparison.lean#L69) | 26,126 → 26,138 | 207,035 → 14,562 | `LineBundle.pull_id` |
| [`IsTranslationLift.pow`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/ThetaStructure.lean#L19) | 1,443 → 1,466 | 433,444 → 239,034 | `LineBundle.pull_id` |
| [`ThetaFamily.IsPointOf.eq_iff`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/IntegralModel/UniversalPoints.lean#L196) | 38,556 → 38,612 | 245,090 → 51,615 | `LineBundle.pull_id` |
| `Pic.pull_comp` | 267 → 556 | 196,362 → 57 | `LineBundle.pull_comp` |
| `LineBundle.pull_comp` | 53 → 580 | 196,300 → 382 | — |
| `Pic.pull_id` | 185 → 323 | 192,533 → 27 | `LineBundle.pull_id` |
| `LineBundle.pull_id` | 30 → 354 | 192,491 → 98 | — |
| `LineBundle.exists_picClass_eq_pull_hyperplane` | 15,485 → 15,734 | 89,619 → 9,742 | `LineBundle.pull_comp` |
| [`IsSectionLift.comp`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/SectionLifts.lean#L171) | 28,370 → 28,997 | 114,043 → 34,446 | `LineBundle.pull_comp`, `LineBundle.pull_id` |
| [`locallyQuasiFinite_of_pull_picClass`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/SectionLifts.lean#L23) | 3,653 → 3,777 | 91,033 → 11,928 | `LineBundle.pull_comp` |
| [`exists_isPullbackVia`](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Shimura/ThetaGroup/SectionLifts.lean#L134) | 21,110 → 21,144 | 209,200 → 209,200 | `LineBundle.pull_id` |


## Which final results use the edits?

The probe follows actual references in local types and values from the
five named results, including generated helpers. Imported external modules
cannot depend on the local graph. An unchanged wrapper can still use a
rewritten theorem indirectly. Each list below gives the public results
whose closure includes the named proof. An arrow marks a change from the
original build to the rewrite. `All five` refers to the following
declarations.

- `riemannHypothesis`
- `riemannZeta_eq_zero_re`
- `LFunction_ne_zero_of_half_lt_re`
- `LFunction_eq_zero_re`
- `LFunction_eq_zero_re_of_isPrimitive`

### Readable · lift

- `New.LineBundle.pull_comp` — All five
- `New.LineBundle.pull_id` — None of the five → All five
- `New.Pic.pull_comp` — All five
- `New.Pic.pull_id` — All five

### Readable · pullbacks

- `New.LineBundle.pull_comp` — All five
- `New.LineBundle.pull_id` — None of the five → All five
- `New.Pic.pull_comp` — All five
- `New.Pic.pull_id` — All five

### Compact · combined

- `LineBundle.exists_picClass_eq_pull_hyperplane` — All five
- `LineBundle.pull_comp` — All five
- `LineBundle.pull_id` — None of the five → All five
- `Pic.pull_comp` — All five
- `Pic.pull_id` — All five
- `ProjSpace.exists_isHomogCoords` — All five

### Compact · lift

- `LineBundle.exists_picClass_eq_pull_hyperplane` — All five
- `LineBundle.pull_comp` — All five
- `LineBundle.pull_id` — None of the five → All five
- `Pic.pull_comp` — All five
- `Pic.pull_id` — All five

## Largest local kernel replay times

These are the five most expensive local modules in each recorded stock
replay of an unmodified edition. Time belongs to the whole module. Run
`proofspeed profile` on one of these names for source attribution. The
[reproduction guide](project-checks.md) explains how to obtain the inputs.

### Readable · original

| Module | Time | Kernel allocations |
| --- | ---: | ---: |
| `Lib.Shimura.ThetaModuli.FamilyFromPoints` | 28.19 s | 221,588,908 |
| `Lib.Cohomology.Etale.Basic` | 25.73 s | 193,007,918 |
| `Lib.PadicComparison.HodgeTate.Map` | 24.20 s | 211,793,659 |
| `Lib.PadicComparison.HodgeTate.GaloisWeight` | 21.61 s | 187,805,451 |
| `Lib.PadicComparison.Crystalline.ComparisonMap` | 20.31 s | 171,629,516 |

### Compact · original

| Module | Time | Kernel allocations |
| --- | ---: | ---: |
| `New.Exchange.GridParameters` | 31.73 s | 251,027,040 |
| `Lib.PadicComparison.CrystallineFrobenius.CrystallineCohomology` | 28.54 s | 229,782,858 |
| `Lib.Adelic.CuspForms.RealConvolution` | 27.20 s | 375,559,272 |
| `Lib.Cohomology.Etale.Functoriality` | 26.44 s | 198,318,567 |
| `Lib.PadicComparison.Crystalline.CrystallineClasses` | 23.13 s | 179,052,333 |

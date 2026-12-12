# Complete GRH builds

Each row refers to a separately built version of the pinned project. Follow
the links to the process readings and the per-module replay data. A dash
means no verified reading for that scope. The [module trials](grh.md)
determine which rewrites pass the performance guard. These full builds
test integration and show where time goes.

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

## Single observations on separate runners

Each process starts with a built project. The Lean graph probe reads local
objects, loads external imports once and replays every local module, then
audits dependencies. The kernel column sums only the replay calls within
that process. Its process column includes the additional work. Lean4Lean
checks the local modules separately against their imports in one invocation.
A matching count of declaration additions and a complete list of module
names are required.

Local counts include independently compiled copies of the same theorem.
The copies column counts additional stock kernel checks in a throwaway
environment. These are already included in the kernel time.

| Build | Local entries | Copies | Lean kernel | Lean graph process | Lean4Lean process |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Readable · original](../results/downstream/48956984652.json) | 64,741 | 285 | 1,123.76 s | 1,268.67 s · 9,734 MiB | — |
| [Readable · lift](../results/downstream/48959947648.json) | 64,741 | 285 | 948.30 s | 1,052.16 s · 9,088 MiB | — |
| [Readable · pullbacks](../results/downstream/48956989280.json) | 64,741 | 285 | 1,072.46 s | 1,181.56 s · 9,096 MiB | — |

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


## Which final results use the edits?

The probe follows actual references in local types and values from the
five named results, including generated helpers. Imported external modules
cannot depend on the local graph. An unchanged wrapper can still use a
rewritten theorem indirectly. Each list below gives the public results
whose closure includes the named proof. `All five` refers to the following
declarations.

- `riemannHypothesis`
- `riemannZeta_eq_zero_re`
- `LFunction_ne_zero_of_half_lt_re`
- `LFunction_eq_zero_re`
- `LFunction_eq_zero_re_of_isPrimitive`

### Readable · lift

- `New.LineBundle.pull_comp` — All five
- `New.LineBundle.pull_id` — All five
- `New.Pic.pull_comp` — All five
- `New.Pic.pull_id` — All five

### Readable · pullbacks

- `New.LineBundle.pull_comp` — All five
- `New.LineBundle.pull_id` — All five
- `New.Pic.pull_comp` — All five
- `New.Pic.pull_id` — All five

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

# ProofSpeed

**Make Lean proofs cheaper to check without changing what they prove.**
ProofSpeed finds expensive kernel reductions, tries replacement proofs and
emits ordinary Lean source in a separate Lake package. A rewrite must preserve
the mathematical interface, pass independent checks and improve measured
kernel replay. Otherwise the original proof stays in the package.

[Get v0.1.0](https://github.com/nazeeh111/ProofSpeed/releases/tag/v0.1.0) ·
[CLI and Lean integration](docs/cli.md) · [Verification](docs/contract.md) ·
[GRH case study](docs/grh.md) · [Full builds](docs/projects.md) · [Results and fallbacks](docs/results.md)

**See one changed proof before installing Lean.** This reads the checked-in Raft report. It needs Python 3.11 or newer, and it does not build Lean.

```sh
git clone https://github.com/nazeeh111/ProofSpeed.git
cd ProofSpeed
bin/proofspeed explain checked/Raft/proofspeed/report.json --compare \
  --name FVSquad.IsContinuousEnts.ICE4_gap_false
```

![Automatic optimization of readable GRH LineBundles. Median Lean kernel replay fell from 4.02 to 1.41 seconds. Whole Lean replay went from 5.73 to 3.13 seconds.](docs/automatic.svg)

In [readable GRH](results/geometry/grh-lift.json), ProofSpeed found four
pullback proofs without being given names or replacement terms. Median
kernel replay fell **64.9%** in `LineBundles`. The same passes reduced it
**37.4%** in the [compact edition](results/geometry/grh-compact-lift.json).
Each trial used five fresh Linux pairs. Lean4Lean and Nanoda were also
faster on both modules. The [diff](bench/geometry/grh-lift.diff) shows how
proofs about quotient classes reuse the corresponding line bundle laws.

Across the [complete readable project](docs/projects.md), four edits
changed 13 compiled proofs in eight modules and reached all five final
theorems. In [four pairs on one host](results/downstream/48963086268.json)
median kernel replay fell **3.62% across all 803 modules**, from 1,364.86
to 1,315.49 seconds. All four pairs were faster. The eight affected modules
alone went from 86.27 to 43.92 seconds. Most of the reduction in kernel
allocations came from files whose source did not change.

The [automatic compact build](results/downstream/48963905323.json) was
faster in three of four pairs. Its median across all 794 modules rose
**0.22%** for kernel time and **0.32%** for whole-process time. The eight
affected modules took 38.6% less kernel time. The complete compact result
is too close to call.

**Which GRH builds ship?** The [complete compact archive](docs/grh.md#import-the-complete-compact-edition)
passed the comparison against its pinned original. The readable edition
ships as geometry modules only. Lean4Lean [timed out in all six attempts](docs/projects.md#separate-workers-for-the-high-memory-module)
on `PeriodCoefficients`, including the original. For a complete readable
build use the [pinned upstream project](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207/grh).

A [separate five-term trial](docs/grh.md) with supplied proofs reduced
compact `ProjectiveSpace` kernel time by 67.5%. The source grew by 38
lines. An [unrelated Raft module](checked/Raft/) saw a 45.1% kernel
reduction and a 3.8% reduction in whole Lean process time.

GRH and Raft are development inputs. **The frozen compiler
kept the originals on all three held-out projects.** It also retained the
originals on a [7,909-line file](docs/measurements.md#separate-large-file-comparison)
and [three more repositories](docs/measurements.md#separate-transfer-study).
Two additional GRH module trials were withheld because Nanoda was slower in every pair.
[Measurements and limitations](docs/measurements.md) gives the full
protocol and the negative results.

To reproduce the automatic GRH experiment, use
[`--pass ext --pass lift` with the 4.35.0 toolchain](docs/grh.md#reproduce-a-transformation).
The quick check below runs without Mathlib.

## Check a proof

Use Python 3.11 or newer, Git and the pinned Lean 4.36.0 release on Linux
or macOS. For the separate 4.35.0 libraries, use the [GRH instructions](docs/grh.md).
The default independent path needs `leanexport`, `nanoda_bin` and
`leanchecker` in the Lean installation.

```sh
git clone https://github.com/nazeeh111/ProofSpeed.git
cd ProofSpeed
lake build proofspeedProbe ProofSpeed.Command
bin/proofspeed verify examples/Triangles Bench.Counts checked/Counts
(cd checked/Counts && lake build && lake env lean proofspeed/Check.lean)
```

This rebuilds a transformed calibration proof, checks its public theorem
roots and uses the results in another Lean file. To check the real Raft
module against its pinned upstream source, build the
[matching Lean4Lean binary](docs/cli.md) and run
`python3 bench/recheck.py --work .work/recheck` in a new work directory.
That command also replays the exported closures, tests rollback and builds
a separate Lake client importing both libraries.

## Find the proof that changed

From this checkout, inspect both sides of the Raft example without building
Lean. The comparison command is newer than the v0.1.0 archive.

```sh
bin/proofspeed explain checked/Raft/proofspeed/report.json --compare \
  --name FVSquad.IsContinuousEnts.ICE4_gap_false \
  --source checked/Raft/proofspeed/original.txt \
  --candidate-source checked/Raft/FVSquad/IsContinuousEnts.lean
```

| Declaration at line 78 | Value nodes | Diagnostic allocations | Diagnostic unfolds |
| --- | ---: | ---: | ---: |
| `ICE4_gap_false` | 102 → 102 | 3,433 → 3,433 | 42 → 42 |
| Generated helper `_proof_1_2` | 402 → 46 | 26,286 → 456 | 903 → 3 |

Reading only the theorem row would miss the entire change. The reduction
occurred inside the helper generated by `omega`. These counts come from diagnostic
rechecks outside the timed replay. [How to read a comparison](docs/cli.md#compare-a-theorem-and-its-helpers).

The replacement uses the existing strict
inequality to contradict equality while retaining the helper's statement.

```diff
-  omega
+  false_or_by_contra
+  as_aux_lemma => exact (Nat.ne_of_lt (by assumption)) (by assumption)
```

The complete [source diff](checked/Raft/proofspeed/change.diff) and
[declaration map](checked/Raft/proofspeed/declarations.json) show three
changed proof bodies. The timed source grew by two lines while its theorem
values fell from 2,388 to 1,732 expression nodes. The two rewritten
arithmetic helpers became axiom-free. Their callers still depend on
`propext`, `Classical.choice` and `Quot.sound`.

Use [`profile --definitions`](docs/cli.md#profile-then-explain) for costs
inside safe definitions. When a generated proof has no source range,
[`explain` can follow its callers](docs/cli.md#follow-a-generated-proof)
back to source lines.

## Try the compiler

```sh
bin/proofspeed survey examples/Triangles Bench --work .work/survey
bin/proofspeed replay-tree checked/Counts Bench.Counts --trace Counts.edges
bin/proofspeed verify-tree examples/Triangles Bench.Counts checked/Counts \
  --check examples/Triangles/Check.lean --json .work/compared.json
bin/proofspeed compile examples/Triangles Bench.Counts --repeat 5 \
  --check examples/Triangles/Check.lean --out .work/optimized
cat .work/optimized/proofspeed/change.diff
bin/proofspeed rollback .work/optimized
```

The output path must be new. Repeating the survey uses module checkpoints.
The trace shows which public theorems actually use a local declaration.
[`verify-tree`](docs/cli.md#compare-two-complete-projects) compares both
compiled projects and recomputes the complete declaration map.
Compilation collects fresh acceptance measurements. Use `#proofspeed`
inside Lean for a read-only diagnostic on one theorem.

```lean
import ProofSpeed.Command

theorem twice : 21 + 21 = 42 := by decide
#proofspeed twice
#print axioms twice
```

## What is covered

- **Contract.** ProofSpeed compares actual expressions, universe parameters,
  imports, names and non-theorem values. It checks transitive axiom allowances
  per declaration and rejects admissions and native trust shortcuts.
- **Evidence.** The [measurement guide](docs/measurements.md) separates
  frontend work, imports, export, kernel replay, memory, source size and term
  size. It includes the independent kernels, the two upstream GRH editions
  on Lean 4.35.0 and Mathlib, comparison tools, regressions and fallbacks.
  Run `python3 bench/report.py --out dist` for the offline HTML report and CSV.
- **Limits.** This experimental compiler targets one module at a time in
  pinned TOML Lake projects. Only run it on code and toolchains you trust.
  Lean elaboration and Lake can execute code. See the [trust boundary](docs/contract.md)
  and [supported layouts](docs/cli.md#toolchain-and-project-limits).

[Contributing and running tests](CONTRIBUTING.md) · [Apache 2.0](LICENSE) · [Notices](NOTICE). Input projects retain their
licenses. The checked packages include their own attribution and original source.

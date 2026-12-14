ProofSpeed v0.1.0 is an experimental open-source compiler for Lean proofs.
It profiles kernel reductions, rewrites theorem bodies and emits importable
Lake packages with declaration maps, source diffs and rollback data.

The automatic passes found four pullback proofs in each GRH edition
without a target list or replacement terms. Median kernel replay fell
**64.9%** in readable `LineBundles` and **37.4%** in compact
`ProjectiveSpace`. Entire Lean process times fell by 45.4% and 32.0%.
Lean4Lean and Nanoda also took less time in both five-pair trials.

Across all 803 readable modules, the automatic rewrite changed 13
compiled proofs in eight modules. The median of four fresh kernel
replays fell **3.62%**, from 1,364.86 to 1,315.49 seconds. Whole-process
time fell 4.29% and peak RSS fell 7.92%. The [paired results](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/projects.md)
show the variation between rounds. The automatic compact build had a 0.22%
higher median kernel time across all 794 modules and a 38.6% lower median
in the eight changed modules. There is no whole-project speedup claim for
this case.

**The complete readable archive is withheld.** Lean4Lean reached its
160-minute limit on `PeriodCoefficients` in all three original and all
three rewritten checks. The [802-module subtotal](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/projects.md#separate-workers-for-the-high-memory-module)
excludes those attempts. Use the [pinned original](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207/grh)
for the complete readable project. Its two geometry packages passed their
own checks.

For the complete compact archive, a [fresh comparison with upstream](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/results/distributions/grh-compact.json)
reproduced the map for 52,272 local entries. Nanoda accepted 209,640
declarations reachable from the five public results. Lean4Lean finished
three paired rounds across all 794 modules.

Five supplied proof terms reduced median kernel replay in the compact GRH
`ProjectiveSpace` module from **7.84 to 2.55 seconds** over five Linux pairs.
The full Lean replay process fell from 10.56 to 5.21 seconds and Nanoda from
64.01 to 57.32 seconds. All 145 declarations retained their mathematical
interfaces. An unchanged upstream importer rebuilt with 43 declarations intact.

The readable field-only trial and the compact coordinate-only trial were
withheld because Nanoda was slower in every pair. The release guard checks
consistent slowdowns as well as medians. The automatic Raft rewrite reduced
kernel time from 10.42 to 5.72 ms
and total Lean replay time from 144.23 to 138.72 ms. GRH and Raft are development inputs. The frozen compiler kept the original proofs on
all three held-out projects. A separate 7,909-line file also retained the
original after the compiler rejected six proposals under the proof contract.
The frozen compiler found no replacement on three additional repositories.
All three fallback packages passed their downstream checks.

[Getting started](https://github.com/nazeeh111/ProofSpeed/tree/v0.1.0) ·
[GRH instructions](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/grh.md) ·
[Whole-project results](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/projects.md) ·
[All comparisons](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/results.md) ·
[What is verified](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/contract.md)

## Choose a download

- **ProofSpeed-v0.1.0-source.tar.gz** includes the CLI, Lean integration, checked examples, tests and reproduction scripts.
- **ProofSpeed-v0.1.0-libraries.tar.gz** contains the Raft log-continuity source port and the Counts calibration package for Lean 4.36.0. **raft.ndjson.gz** and **counts.ndjson.gz** are their independently checked theorem closures.
- **grh-compact-full.tar.gz** contains all 794 local modules in the compact import graph, with the four automatic edits. Rebuild with Lean 4.35.0 and [import Main](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/grh.md#import-the-complete-compact-edition) for all five public results.
- **grh-lift.tar.gz** and **grh-compact-lift.tar.gz** contain the automatically selected field and quotient rewrites in their respective GRH editions.
- **grh-compact-combined.tar.gz** contains the five supplied edits for Lean 4.35.0 with the pinned Mathlib. **grh-compact-pullbacks.tar.gz** and **grh-pullbacks.tar.gz** contain the four supplied pullback edits in the compact and readable editions respectively. Use one GRH archive at a time. The packages reuse module names and require the external dependencies.
- Open **ProofSpeed.html** locally to compare time, peak RSS and proof sizes. **measurements.csv** gives the same data in native units. **ProofSpeed-v0.1.0-evidence.tar.gz** contains the records, inputs and analysis scripts.
- **ProofSpeed-v0.1.0-maps.tar.gz** contains the complete [declaration maps](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/project-checks.md#inspect-the-maps-without-building-lean) for all four GRH comparisons. They include every local module, generated declarations and transitive axiom sets. The maps record experiments independently of which source packages passed the distribution checks.
- **release.json** binds the source commit, toolchains, check results and asset digests. **SHA256SUMS** covers every other uploaded file.

## Verify a proof

Download the named assets into a new directory for the checksum step.
Skip GitHub's automatic ZIP and tar.gz source links. To check the assets
against a separate Git checkout, follow the
[archive verification instructions](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/cli.md#check-the-release-downloads).
On macOS,
use `shasum -a 256 -c SHA256SUMS`. For the example below, install the
pinned Lean 4.36.0 release and Python 3.11 or newer.

```sh
sha256sum --check SHA256SUMS
tar -xzf ProofSpeed-v0.1.0-source.tar.gz
cd ProofSpeed
lake build proofspeedProbe ProofSpeed.Command
bin/proofspeed verify examples/Triangles Bench.Counts checked/Counts
(cd checked/Counts && lake build && lake env lean proofspeed/Check.lean)
```

Use the [measurement guide](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/measurements.md)
for fresh-pair thresholds, separate checker scopes, cache conditions,
regressions, fallbacks and the early Nanoda printer warning. A new run can
make a different performance decision. Use only trusted projects and
toolchains. Lean elaboration and Lake can execute code.

ProofSpeed v0.1.0 is an experimental open-source Lean proof compiler. It
profiles reductions, rewrites proof bodies and emits an ordinary Lake
package with a declaration map, a source diff and rollback data.

The release includes two checked libraries on Lean 4.36.0. In the Raft
log-continuity module, median kernel replay fell from 10.42 to 5.72 ms
across five Linux pairs. Whole Lean process time fell from 144.23 to
138.72 ms. Counts is a synthetic calibration case. The automatic compiler
retained the originals on all three held-out projects. A separate set of
measurements covers the two pinned GRH editions on Lean 4.35.0 and Mathlib.

[Start here](https://github.com/nazeeh111/ProofSpeed/tree/v0.1.0) ·
[Measurements and limitations](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/measurements.md) ·
[Trust boundary](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/contract.md)

## Choose an asset

- Download the **source** archive for the CLI, Lean integration, tests and benchmarks.
- The **libraries** archive contains two importable source packages, each with its own license.
- The **evidence** archive contains the public receipts, inputs and analysis scripts. Use the source archive to rerun the experiments.
- Open **ProofSpeed.html** locally to explore timings, memory and proof sizes, or use **measurements.csv**.
- **counts.ndjson.gz** and **raft.ndjson.gz** are independently checked theorem closures. The release JSON records the source commit, checks and dependencies.

After downloading all assets into a new directory, verify them and build the CLI.

```sh
sha256sum --check SHA256SUMS
tar -xzf ProofSpeed-v0.1.0-source.tar.gz
cd ProofSpeed
lake build proofspeedProbe ProofSpeed.Command
bin/proofspeed verify examples/Triangles Bench.Counts checked/Counts
```

Use the matching Lean 4.36.0 release, Python 3.11 or newer, and a POSIX system.
For macOS, `shasum -a 256 -c SHA256SUMS` checks the downloaded files.

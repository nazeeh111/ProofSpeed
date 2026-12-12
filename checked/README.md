# Checked libraries

Each subdirectory is an independent source package pinned to Lean 4.36.0.
It has its own license, a Lake manifest, a consumer in `proofspeed/Check.lean`,
a declaration map, a source diff and the exact original source for rollback.
No ProofSpeed import or modified Lean installation is needed to use a library.

| Package | Import | Changed bodies | Original |
| --- | --- | ---: | --- |
| [Raft](Raft/) | `FVSquad.IsContinuousEnts` | 3 of 18 declarations | [Pinned source and license](Raft/UPSTREAM.txt) |
| [Counts](Counts/) | `Bench.Counts` | 3 of 9 declarations | [Calibration project](../examples/Triangles/) |

Use a fresh checkout or an extracted release directory. From `checked/Raft`, run

```sh
lake build
lake env lean proofspeed/Check.lean
```

In a separate project on the same toolchain, adjust the relative path in
this Lake dependency to point at the extracted package.

```toml
[[require]]
name = "FVSquad"
path = "../checked/Raft"
```

```lean
import FVSquad.IsContinuousEnts

open FVSquad.IsContinuousEnts
example : isContinuousEnts [5] [9] = false := ICE4_gap_false 5 9 (by decide)
#print axioms ICE4_gap_false
```

The performance decision comes from [five paired Linux rounds](../results/recheck/).
The checked-in reports describe an additional rebuild on macOS. The Raft file
includes a final attribution comment absent in the timing run. The checker
compared both builds and their exported theorem closures agree byte for byte.
Raft is an unchanged upstream module before optimization, ported from the
project's Lean 4.28.0 pin to 4.36.0. No other Raft modules are included.

[Recheck both packages](../bench/recheck.py) from the repository root with
the pinned tools installed. It fetches the trusted Raft source, checks the
maps, compares the proof exports with the recorded digests, builds a new
client with both imports and rolls back a disposable copy of each package.

# Using ProofSpeed

Use a POSIX machine with Python 3.11 or newer, Git and an exact Lean release
with Lake, leanexport, leanchecker and nanoda_bin. The Python driver uses
only the standard library. Run commands from the checkout root unless a
command changes directories.

## Check the release downloads

For a local build from Git, skip this step. To check a downloaded release,
place exactly the published assets in an empty directory. Leave out
GitHub's two automatically generated source links. Run the following from
a trusted checkout at the tagged commit, with the downloads in
`.work/downloads`. This step uses only Python and Git.

```sh
python3 -I bench/release.py .work/downloads --verify "$(git rev-parse 'v0.1.0^{commit}')" --git-tree
```

This checks the manifest, checksums, archive inventories, source headers,
library decisions, proof exports and complete maps. It compares the paths,
file contents and executable bits of the source, library and evidence
archives to Git. It also regenerates the tables, figures, HTML and CSV from
the evidence. These checks do not run Lean. For a fresh proof check, follow
the [verification instructions](#verify-or-roll-back).

For an end-to-end check, build the compiler and matching Lean4Lean
as described below, then run
`python3 bench/recheck.py --work .work/fresh --assets .work/downloads`.
This fetches the pinned Raft source. The checker compares the downloaded
closures with fresh exports. A separate client imports both packages and
prints the axioms of all six changed declarations, including two generated
helpers, plus the public gap and overlap theorems. Disposable copies are
rolled back, rebuilt and checked against the original axiom lists. The
fresh results must agree with `release.json`.

## Build the compiler

```sh
lake build proofspeedProbe ProofSpeed.Command
bin/proofspeed --version
bin/proofspeed --help
```

The repository pins Lean 4.36.0. For the matched Lean4Lean checker, use a
new directory. A bundled Lean4Lean may expect a different object header.

```sh
python3 bench/fetch.py lean4lean .work/l4l
(cd .work/l4l && lake build lean4lean)
export PROOFSPEED_LEAN4LEAN="$PWD/.work/l4l/.lake/build/bin/lean4lean"
```

## Profile, then explain

```sh
bin/proofspeed profile examples/Triangles Bench.Counts --json .work/profile.json \
  --engine leanchecker --engine lean4lean --engine nanoda --repeat 3
bin/proofspeed explain .work/profile.json --name Counts.edges \
  --source examples/Triangles/Bench/Counts.lean
bin/proofspeed survey examples/Triangles Bench --work .work/survey
bin/proofspeed profile examples/Triangles Bench.Counts --definitions --json .work/values.json
bin/proofspeed explain .work/values.json --name Counts.pairs \
  --source examples/Triangles/Bench/Counts.lean
```

`profile` reports loading, frontend execution, replay, declaration costs,
transitive axioms, kernel unfold counters and file sizes. Supplying a checker
adds fresh process timings for replay, export and that checker. `--top`
controls how many entries are printed. An explanation can also read a
package report, with `--candidate` for the trial. A source excerpt is shown
only when its digest matches the profile. Generated helpers are attributed
by dependency edges. Unfold counts identify frequent reductions. They do
not measure how many nanoseconds each reduction cost.

Pass `--definitions` to profile safe definitions alongside theorems. Their
diagnostics include the declaration line when available and a separate
kernel recheck of the value. Lean can spend significant time checking
proofs inside a structure-valued definition. This flag leaves every
definition frozen. Its source locations are separate from editable spans,
and its checkpoints are separate from theorem-only profiles. Opaque
values, partial functions and compiler-only code do not get definition
diagnostics.

`survey` walks the local imports of a Lake target. Its index is written
after every module. A rejected module is marked failed and makes the
command exit unsuccessfully. Repeating a profile or survey reuses the
matching module checkpoints. The key includes the Lake trace, source,
object parts, configuration, dependency manifest, probe and Lean release.
Each completed profile has a SHA-256 checksum of its contents. Missing,
truncated, corrupt or older unchecksummed profiles are recomputed on use.
The checksum detects accidental damage. Treat the work directory as trusted.
Use `--fresh` to ignore a checkpoint. Preserve the work directory to resume.
Profiles are for diagnosis. Compiling always obtains new acceptance samples.
An explicit JSON destination may be a new file or an earlier report of the
same command. Other existing files and symbolic links are refused.

## Compare a theorem and its helpers

In the current checkout, try a recorded comparison before installing Lean.

```sh
bin/proofspeed explain checked/Raft/proofspeed/report.json --compare \
  --name FVSquad.IsContinuousEnts.ICE4_gap_false
```

Read left to right from original to candidate. The caller stays at 42
diagnostic unfolds. Its generated helper drops from 903 to 3 and its
recorded axiom list becomes empty. The caller still has dependencies on
axioms. Counts belong to individual declarations and cannot be summed
across callers that share a helper. An unmeasured diagnostic has no
numeric value.

To read both proofs, append `--source checked/Raft/proofspeed/original.txt`
and `--candidate-source checked/Raft/FVSquad/IsContinuousEnts.lean` to the
command. Each excerpt comes from the same byte snapshot as its digest
check. The command reapplies the recorded edits in memory. In this release
the first 5,064 bytes of the distributed candidate match the recorded
measurement digest. Its last 154 bytes contain the attribution notice.
Restore the packaged revision if a file differs. A damaged profile checkpoint
can be rebuilt with `profile --fresh`.

For an accepted compiler report, both single-side views check the complete
map and projected edit ranges even when inspecting only one source. With
`--source` the original view reapplies edits against the recorded digest.
The candidate view checks the emitted bytes at every replacement. Standalone
profiles and rejected trials remain inspectable without a paired map.

For a named declaration, `--source` shows the whole recorded proof body.
The overview still limits excerpts to 320 characters. The inspector checks
the order and byte ranges of recorded tactics and matches their names
against the supplied bytes. Tactics in the declaration header appear
separately. A certificate edit has to match its recorded tactic site when
that metadata exists. Edits must lie inside the named source proof and
project to the candidate proof after earlier replacements shift its bytes.

A source edit can change only a generated helper's value hash. For its
recorded owners, repeat the comparison with
`--name FVSquad.IsContinuousEnts.ICE4_gap_false._proof_1_2`. The owner
lists follow graph edges. Source checks do not reparse a file in Lean
or recover omitted metadata in older profiles.

The paired view needs an accepted report and a fully qualified name.
It checks the recorded Lean versions, declaration map and value hashes,
then follows the dependency edges on **both** sides. A helper whose caller
changed can therefore appear on only one side of the ownership relation.
Use `--candidate` alone for a trial. Python callers can use
`proofspeed_cli.inspect.compare_declarations(report, name)` for the paired
rows. These are checks of recorded data. A matching value hash cannot
establish theorem validity. [Rebuild and verify](#verify-or-roll-back)
against the original project to check the package independently.

## Follow a generated proof

An equation compiler can generate a costly auxiliary proof without a
direct source range. The following example downloads the pinned Binomial
input and builds a standalone package from its original source.

```sh
python3 -c 'from pathlib import Path; from bench.cases import prepare; prepare("binomial", Path(".work/binomial"))'
bin/proofspeed profile .work/binomial/standalone Tautology.Nat.Binomial \
  --definitions --json .work/binomial/profile.json
bin/proofspeed explain .work/binomial/profile.json \
  --name Tautology.Nat.binom_symm_of_le._proof_1_6 \
  --source .work/binomial/standalone/Tautology/Nat/Binomial.lean
```

On Lean 4.36.0, the helper accounts for 3,081 diagnostic unfolds, including
252 of `List.rec`. The nearest located caller is
[`Tautology.Nat.binom_symm_of_le` at line 108](https://github.com/siqiliu-tsinghua/tautology/blob/261012c7540673d59a4015371b7618b7573d43da/Tautology/Nat/Binomial.lean#L108),
two dependency edges away. For declarations without a range or editable
owner, `Used from` follows the graph toward callers. `Depends on` follows
it toward the constants they use. The search stays inside this module and
stops at the nearest recorded locations in each direction. A line found
this way identifies a place to start reading. It grants no permission to
edit the corresponding source.

## Replay the local import graph

```sh
bin/proofspeed replay-tree checked/Counts Bench.Counts --trace Counts.edges \
  --json .work/tree.json
```

The probe follows compiled module headers, loads the external dependencies
once and calls Lean's stock replay on each local module in dependency
order. It rejects shadowed definitions and incompatible theorem copies.
When siblings generate the same theorem, the probe checks the additional
body separately and audits all of its dependencies. It records each
local source digest from the Lake trace. The
kernel total is the sum of the replay calls. The separate process time
also includes reading objects, external imports and auditing dependencies.
Use `survey` for resumable, detailed source profiles. Each `replay-tree`
call starts a fresh process.

For a complete declaration inventory, use the following command.

```sh
bin/proofspeed replay-tree checked/Counts Bench.Counts --declarations \
  --json .work/graph-with-declarations.json
```

The output groups names by module in `tree.declarations`. It records
universe parameters, type and value hashes, sizes, transitive axiom names
and whether each entry was replayed. A runtime-only helper has a null
axiom field. Independently generated copies remain separate. The inventory
requires every copy of a theorem to have the same transitive axiom set.
Index construction takes place after the timed kernel calls.

Repeat `--trace NAME` to find which public theorems of the root module use
a local declaration in their types or values, transitively. The closure
includes the root itself. In the released Counts package the proof of
`Counts.edges` reaches all four public theorems. The original module has
only one such use. A module can import another without using any specific
theorem from it. This command measures local replay and reports dependencies.
It issues no performance decision.

## Compile a separate package

```sh
bin/proofspeed compile examples/Triangles Bench.Counts --check examples/Triangles/Check.lean \
  --out .work/my-counts --repeat 5 --engine nanoda --engine lean4lean --engine leanchecker
cat .work/my-counts/proofspeed/change.diff
(cd .work/my-counts && lake build && lake env lean proofspeed/Check.lean)
```

The destination must be new. Repeat `--only NAME` to limit eligible source
theorems. Repeat `--pass` to select `share`, `symmetry`, `lemma`, `decide`
or `certificate`. The additional opt-in `--pass ext` reads the carrier of
a structure equality from its kernel type. It looks for a matching
extensionality theorem and tries field proofs when `rfl` cost at least
10,000 diagnostic unfolds. The opt-in `--pass lift` looks for a quotient of
indexed representatives. If a lower-level law and a lemma relating the two
operations are in scope, it tries to reuse them instead of reducing the
quotient operation directly. Both passes go through the same contract and
timing checks. They can run together with `--pass ext --pass lift`.
Alternatively use [whole-body hints](contract.md).
`--timeout` bounds each subprocess in seconds. The default is 1,800.

Exit 0 means the package was checked, including a possible safe fallback.
With `--require-change`, a safe fallback exits 2. Failure to establish a
baseline or publish a checked package exits 1. Argument errors follow Python
argparse conventions. Inspect the printed outcome and JSON report.

| Path under the output | Use |
| --- | --- |
| `lean-toolchain`, `lakefile.toml`, `lake-manifest.json` | Exact Lean release, library targets and locked dependencies |
| Module paths ending in `.lean` | Ordinary Lean code, including reachable local imports |
| `proofspeed/Check.lean` | Import and optional consumer statements |
| `proofspeed/declarations.json` | Original and emitted names, types by lookup hash, universes, dependencies, axiom sets, source ranges, owners and changed bodies |
| `proofspeed/report.json` | Profiles, proposed edits, isolation, replay evidence and the decision |
| `proofspeed/change.diff` | Unified diff against the original, empty on fallback |
| `proofspeed/original.txt`, `proofspeed/state.json` | Original bytes and rollback digests |

The private work directory defaults to `.proofspeed` in the input project.
Each `run-*.json` journal is updated during the run and after each measurement.
A journal can be incomplete. Only the checked output is a distribution.
Review the upstream source, original backup, consumer, manifest and licenses
before sharing that distribution. The CLI does not publish user projects.

## Verify or roll back

Supply a separately trusted original. The verifier replays the contracts,
reconstructs both sides of the declaration map, exports the theorem roots,
runs the requested engines and checks the consumer. For each entry it
compares names, module, kind, universes, type lookup hash, proof-change
status, kernel replay eligibility, source spans, helper owners, value sizes,
local dependencies and transitive axiom sets. Structural expression checks
establish the interface independently of the map. The rule label describes
the compiler's proposal. Verification does not repeat discovery or the
performance decision. `--export` writes the validated closure to a new file, compressed
when the filename ends in `.gz`.

```sh
bin/proofspeed verify examples/Triangles Bench.Counts checked/Counts \
  --engine nanoda --engine lean4lean --engine leanchecker \
  --export .work/counts.ndjson.gz --json .work/verification.json
bin/proofspeed rollback .work/my-counts
(cd .work/my-counts && lake build)
```

Rollback is idempotent. It refuses changed backups and source edits made
since emission. The diff, decision and map remain a record of the original
compilation. After rollback, verification checks the original side of
the map and requires the original proof bodies. It cannot audit a former
replacement that is no longer installed.

## Compare two complete projects

Use `verify-tree` when an edited file is a dependency of the root module,
or when the distribution includes a full graph map. Supply a separately
trusted original and the corresponding root name. Start in the ProofSpeed
checkout. This small example verifies a one-module graph.

```sh
bin/proofspeed verify-tree examples/Triangles Bench.Counts checked/Counts \
  --check examples/Triangles/Check.lean --json .work/compared.json
```

For a complete GRH archive, extract it beside the ProofSpeed checkout into
a new directory. Prepare the matching Lean 4.35.0 probe. Set `original`
to the upstream edition directory and `library` to the extracted
`ProofSpeed` directory. Fetch the pinned Mathlib cache in each, then run

```sh
bin/proofspeed verify-tree "$original" Main "$library" \
  --map "$library/proofspeed/declarations.json" --timeout 18000 \
  --json .work/verified-grh.json
```

Both Lake projects must use the same Lean release and the same locked
dependency list. The verifier builds them, checks a consumer on both
sides and replays every local module against the actual imports. It
compares both visibility levels, rechecks changed proof groups against
the original parents, and computes an axiom allowance for every local
entry. `--map` is optional. It requires an exact match with a complete
map or the map in an earlier `verify-tree` report. The per-module maps
distributed with the smaller libraries use the separate `verify` command.

By default Nanoda checks a fresh export of the candidate root module's
public theorems, including imported dependencies. Use `--export FILE.gz`
to retain those checked bytes. `--engine` options replace the default.
With `--engine lean4lean`, the checker must report the same local module set
and declaration additions as the stock kernel. The command uses one
process per independently addressable module prefix. Its report records
individual wall times and peaks, their time sum and the maximum process
peak. If one prefix selects extra objects, verification fails. A checker
failure stops the comparison. If necessary the verifier
also runs Lean from export, as in `verify`. The report describes the
current builds. It does not repeat a performance decision. A full check
can take hours.

On the tested Apple silicon host, the pinned Lean4Lean for 4.36.0
terminated with signal 11 when invoked on the common prefix of two
test modules. Both individual invocations succeeded. This is why
`verify-tree` isolates independently addressable names. If one module's
full name is itself another module's prefix, Lean4Lean can still select
both. The driver rejects any failure or coverage mismatch.

## Import the diagnostic in Lean

In another Lean 4.36.0 Lake project, a local dependency can point to the checkout.

```toml
[[require]]
name = "proofspeed"
path = "../ProofSpeed"
```

```lean
import ProofSpeed.Command

theorem twice : 21 + 21 = 42 := by decide
#proofspeed twice
#print axioms twice
```

The diagnostic also accepts a safe definition, for example
`def advance (n : Nat) := n + 1` followed by `#proofspeed advance`. It checks a copy of the value under a fresh name
in a temporary kernel environment. It reports transitive axioms and a
source line when available. No declaration is added to the live
environment. The checked libraries need no ProofSpeed dependency.

## Toolchain and project limits

The [cross-platform checks](../results/toolchains.json) compiled the
same Counts and Raft sources on Linux x86-64 and macOS arm64 with
Lean 4.35.0 and 4.36.0. The [four clean jobs](https://github.com/nazeeh111/ProofSpeed/actions/runs/48979005358)
built the Lean extension, rechecked the original and rewritten
expressions, used the downstream examples and ran Lean4Lean, Lean from
export and Nanoda. They also verified rollback. For each Lean release,
the uncompressed export digest agreed across both systems. A
[second build](https://github.com/nazeeh111/ProofSpeed/actions/runs/49031944913)
with source locations for recursive declarations reproduced all eight
export digests.

| Lean | Counts export | Raft export | Axioms of `ICE4_gap_false` before and after |
| --- | ---: | ---: | --- |
| 4.35.0 | 48 declarations | 1,013 declarations | `propext`, `Quot.sound` |
| 4.36.0 | 48 declarations | 1,041 declarations | `propext`, `Quot.sound`, `Classical.choice` |

The Raft file is a source port. Its upstream version uses Lean 4.28.0.
A version change can change the proof produced by a tactic. Keep the pin
fixed when comparing a rewrite with the original. The distributed Counts
and Raft packages and their performance results use 4.36.0. The GRH
experiments use 4.35.0 on Linux.

To repeat the small correctness checks, build the matching probe and
Lean4Lean as described here, then run
`python3 bench/portable.py 4.36.0 .work/ports36`. For 4.35.0, replace
the version and specify a different new directory. Temporary copies
receive the selected toolchain pin. The original files are untouched.

The driver accepts Lean 4.36.0 and 4.35.0 at the [recorded commits](../proofspeed_cli/project.py).
Build a separate probe for each release. With a matching Lean and Lake on
PATH, an isolated 4.35.0 build can be made as follows.

```sh
mkdir -p .work/lean35-probe
cp -R lakefile.toml lake-manifest.json Main.lean ProofSpeed.lean ProofSpeed .work/lean35-probe/
echo leanprover/lean4:v4.35.0 > .work/lean35-probe/lean-toolchain
(cd .work/lean35-probe && lake build proofspeedProbe)
export PROOFSPEED_PROBE="$PWD/.work/lean35-probe/.lake/build/bin/proofspeedProbe"
python3 bench/fetch.py lean4lean .work/l4l35 --lean 4.35.0
(cd .work/l4l35 && lake build lean4lean)
export PROOFSPEED_LEAN4LEAN="$PWD/.work/l4l35/.lake/build/bin/lean4lean"
```

Unset both overrides when switching back to the default version. Project
support is deliberately narrow. Use LF source files, unquoted dotted
module names, `lakefile.toml`, the standard package directory, full Git
revisions and supported Boolean or natural Lean options. Quoted module
components, path dependencies, custom plugins, arbitrary compiler flags,
`lakefile.lean` projects and custom build systems are outside this release.
Timed checking uses POSIX `wait4` on Linux or macOS.

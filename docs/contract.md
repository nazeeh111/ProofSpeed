# What a changed proof has to pass

ProofSpeed is a source-to-source compiler for trusted Lean projects. The
[Lean probe](../ProofSpeed.lean) uses the stock kernel, and the
[driver](../proofspeed_cli/compiler.py) treats every proposed replacement as
speculative. The unit of acceptance is one module. Outputs include its local
import closure. Inputs are never patched in place.

## Freeze the reference

1. Read the release pin, Lake TOML and manifest. Require the recorded Lean
   commit for the compiler and probe. Build the precise Lake module, inspect
   its source trace and check the dependency Git revisions and tracked files.
2. Recompile the unmodified source in isolation. Compare the resulting
   declarations, including proof values, with the Lake target. Ask Lean which
   object a module import resolves to. A stale source root or the wrong
   object invalidates the baseline.
3. Run the frontend synchronously to record command and proof ranges as
   UTF-8 byte offsets. The separate object reader loads the exported module
   and available server and private parts. Only the exported and final full
   declaration tables enter the comparison. The intermediate editor data
   is outside the mathematical interface.

## Compare actual expressions

Both alternatives must have the same imported modules, flags and declaration
sets at the checked levels. Public and private names, declaration kinds,
universe parameter lists, kernel types including binder metadata, and all
non-theorem bodies stay fixed. Theorem bodies may differ. The comparison is
structural and can reject a mathematically equivalent reformulation. A
`type_hash` helps find candidates and navigate the map. Hashes never establish
statement equality.

The probe replays both full tables with `Kernel.Environment.replay` against
one parent environment. It follows constants used in types and values and
propagates axiom names back through dependent declarations to a fixed point.
Every declaration's new set must be a subset of its own old set. Both sets
must stay within `propext`, `Quot.sound` and `Classical.choice`. A use of
choice elsewhere in the same module gives an axiom-free theorem no additional
permission.

Local axiom declarations, admissions, native evaluation trust primitives,
unsafe or partial mathematical declarations and unknown dependencies fail.
Lean can emit a recursive compiler companion ending in `._unsafe_rec` or
a constructor-index implementation ending in `.ctorIdx._impl`. The probe
requires a corresponding safe declaration. For the index implementation
it also checks the multi-constructor type, matching signature and runtime
tag expression. These values must stay structurally identical, are marked
`kernel_replayed: false` in the map and cannot be used by replayed mathematics. This exception covers code generation.
The tool makes no runtime equivalence claim for generated native code.

## Propose, isolate, retest

The [frontend](../ProofSpeed/Source.lean) identifies simple declaration
bodies and nested tactic syntax. The [optimizer](../proofspeed_cli/optimize.py)
can share a preceding theorem, reverse an equality, apply a library lemma or
use a kernel-checked decision proof for ground arithmetic. The
[certificate search](../proofspeed_cli/search.py) tests direct terms at up to
24 costly parsed tactic sites. If the instrumented file fails to elaborate,
the driver tries smaller groups, with at most seven searches. It keeps only
observations from successful groups. Timeouts and signals stop retries. For some `omega` calls, a direct contradiction
inside `as_aux_lemma` preserves the type and name of the original generated
helper. The trace and fallback branches exist only in search copies.

Two optional passes address expensive conversions. For a structure equality,
`ext` looks up an extensionality theorem for the carrier in the kernel type
and tries proof by fields. For a quotient of a sigma type, `lift` looks for
a law on representatives and a theorem stating how their operation maps into
the quotient. Candidate names follow a naming convention. The probe also
checks the constants used in their types. A match merely proposes a term.
The [quotient test](../tests/Quotient.lean) uses a different carrier and
operation from GRH. The [structure test](../tests/extensional.py) exercises
a failed contract even though the proposed term does less work.

The [planner](../proofspeed_cli/plan.py) bisects failing groups with up to 12
trials. It rechecks the actual union it will use and rejects changes outside
the edited owners, their generated theorem helpers and dependent declarations.
Several small edits can pass together. There is no per-edit speedup guarantee.

A trusted hint file is a nonempty JSON object mapping full theorem names to
single Lean terms. Each replacement must occupy the complete parsed body.
The compiler refuses common trust shortcuts before elaboration. Example for
the calibration module follows.

```json
{
  "Counts.handshakes": "@_root_.Counts.edges",
  "Counts.reversed": "Eq.symm _root_.Counts.edges"
}
```

```sh
bin/proofspeed compile examples/Triangles Bench.Counts --hints hints.json \
  --check examples/Triangles/Check.lean --out .work/hinted
```

## Replay and package

The emitted source must support the same consumer. Supply typed uses via
`--check` for meaningful downstream coverage. Without it the consumer imports
the module. The compiler exports the closure of all non-private, non-internal
theorem roots with `leanexport`. It checks metadata, the presence of every
root, the declaration count and the exported axiom list. Identical closure
digests across a purported rewrite are rejected.

| Engine | Scope and receipt |
| --- | --- |
| Lean probe | Stock replay of the module against prebuilt imports. Source, import and diagnostic phases are timed separately. |
| Lean4Lean | Independent implementation, checking a named module with its imports available. Its checked count must match the number of kernel declarations. An inductive block is one addition, with constructors and recursors checked separately. |
| Nanoda | Independent kernel checking the theorem closure including reachable imports. The release driver requires an exact count and matching printed axiom list. |
| Lean from export | Stock `leanchecker --from-export` checks the same closure. This is a second input format for Lean. |

Default compilation requires Nanoda and Lean from export. Explicit
`--engine` options replace those defaults and must include Nanoda or
Lean4Lean. Selecting only Lean4Lean also runs Lean from export so that a
checker reads the distributed bytes. Release checks use all three adapters. Timings must pass the
[median and paired performance tests](measurements.md). A new Lake build then checks the candidate
and runs the consumer outside the input build path. The compiler compares
each staged module to its measured or unchanged counterpart. External
dependencies can be reused from the pinned package store. No cache symlinks
are distributed.

If a candidate fails validation or regresses, the compiler emits the original
with the rejection recorded. An invalid original, unavailable trusted baseline,
unsupported layout or failure to rebuild even the original is a hard error.
A hard error never authorizes an unverified rewrite.

## Comparing complete builds

The [complete project verifier](../proofspeed_cli/tree.py) reads both sets
of compiled module parts. The [GRH comparison](../bench/interfaces.py)
uses this same structural check. It compares the exported and full declaration tables
for *every* local module, including generated names and all definition
bodies. It collects changed proof names using actual expression equality.
A changed module then goes through the module checker against the original
parents. The new proof cannot require an axiom that was absent from the
corresponding original proof.

This last condition composes in dependency order. For unchanged proofs the
local expressions and dependency names agree, so any change to their
transitive axiom sets can only remove an axiom previously used by a parent.
For changed proofs the check uses the old parents as an upper bound. A
separate [stock graph replay](../ProofSpeed/Tree.lean) rebuilds the actual
local environment from the external imports for each alternative. This
matters because a successful name and type inventory alone would say
nothing about whether the modified proof terms check.

### The same theorem in two sibling files

[Lean can generate the same theorem in different files](https://github.com/leanprover/lean4/blob/eb6cafb7290e8bd5f2937522d8d804f58f02bafc/src/Lean/Environment.lean#L2249-L2286).
Ordinary replay may reuse the first theorem. Whole-project replay checks
an additional copy against the same type under a fresh name in a throwaway
kernel environment. It counts that check and includes dependencies of the
additional body in the axiom audit. The temporary name cannot appear in any
subsequent module. Mismatched interfaces, recursive copies and duplicate
non-theorems are rejected. Some copies depend on different private helpers,
such as the splitters generated for `compUpTo.eq_def` in compact GRH.
For a trace, the probe follows the edges common to all copies and,
separately, the union of their edges. It reports a result only when the
two reachability bounds agree on the requested declaration. This can
conservatively reject a trace. The axiom audit always covers the union.
This rule applies to replay of sibling modules. The compiler still rejects
a local declaration shadowing a direct or transitive import.
[The regression fixture](../tests/duplicates.py) checks a shared dependency
and three copy-specific ones. It also puts an admission only in the second
copy and requires rejection.

## What to trust

Use trusted checkouts, build directories, plugins, hints, consumers, toolchain
binaries and checker paths. Lake scripts, tactics, elaborators and
initializers can execute code before comparison. This tool does not sandbox
them or detect a deliberately compromised compiler, fake checker, forged
import object or concurrent modification. Build cleanly for independent
verification. A checker hash records the executable used. Review the source
and install only a matching checker.

The contract covers kernel declarations. It does not establish equality of
editor state, documentation, notation extensions, tactics, attributes,
automation behavior, execution time of generated code, or every possible
downstream project. The supplied consumer and the [separate client](../bench/recheck.py)
exercise concrete imports. For the limits of Lean's own replay and external
checking, see the [Lean validation reference](https://lean-lang.org/doc/reference/latest/ValidatingProofs/).

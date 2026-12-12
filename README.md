# ProofSpeed

ProofSpeed profiles Lean proofs and rewrites expensive proof bodies in ordinary Lean
source. A rewrite has to survive structural comparison, kernel replay, a consumer
import and an independent checker before it can replace the original in the output.

**Experimental.** This first version targets a single module at a time in pinned
Lake projects. Its first passes reuse earlier theorems, reverse equalities and
replace certain ground computations with small certificates. It leaves the input
tree intact. It makes no claim about a whole-library speedup.

## Try it

Use a POSIX machine with Python 3.11 or later and Lean 4.36.0, including Lake,
leanexport, leanchecker and nanoda_bin. From the checkout, run

```sh
lake build proofspeedProbe
bin/proofspeed profile examples/Triangles Bench.Counts
bin/proofspeed compile examples/Triangles Bench.Counts \
  --check examples/Triangles/Check.lean -o /tmp/counts-checked
cd /tmp/counts-checked
cat proofspeed/change.diff
lake build
lake env lean proofspeed/Check.lean
```

The deliberately redundant [calibration example](examples/Triangles/Bench/Counts.lean)
computes how many pairs can be formed from 768 objects. A candidate proves the
count once and uses it for the other two statements. The kernel still checks the
number. The command emits the original if the performance gate fails. Use a new
output path for the next run.

The output includes the pinned package, the exact original file, a unified diff,
a JSON declaration map and a report with raw samples. From the checkout,
`bin/proofspeed rollback /tmp/counts-checked` restores the saved source and refuses
to overwrite subsequent edits. Rebuild after rollback.

## Trust boundary

Run only on projects you trust to execute. Lake and elaboration can execute code.
ProofSpeed does not sandbox them. The checker reads the full module, compares
the imported interface and private declaration table, and replays each version
against the same parent environment. It checks actual expressions, including
binder annotations and universe parameters. Report hashes assist lookup only.
The resulting dependency graph must use at most the original axioms of each
declaration, within `propext`, `Classical.choice` and `Quot.sound`.

The stock exporter produces a closure of the public theorem roots for Nanoda
and leanchecker. This complements module replay, which assumes built imports.
A compiled module can contain code-generation companions such as `_unsafe_rec`.
These must remain identical and cannot be used by a replayed proof.

Run `bin/proofspeed --help` for commands. The code is licensed under
[Apache 2.0](LICENSE). Input projects retain their own licenses.

# Working on ProofSpeed

A useful regression case has a trusted Lean source, an immutable revision
and a downstream use of a named theorem. Include the original input hash,
Lean version, proposed diff and the first failure or performance decision.
For a large project, link to a public revision or use a shareable example.
Only run checkouts and dependencies you trust. Building a Lean project
can execute code.

## Test a change

Use Python 3.11 or newer and the pinned Lean 4.36.0 release. These commands
run the local Python tests and check the Lean integration.

```sh
python3 -m unittest discover -s tests
lake build proofspeedProbe ProofSpeed.Command
lake env lean tests/Command.lean
```

Build [the matching Lean4Lean executable](docs/cli.md#using-proofspeed)
and set `PROOFSPEED_LEAN4LEAN` for the end-to-end tests. Choose an
appropriate test for the change.

| Command | What it exercises |
| --- | --- |
| `python3 tests/contracts.py` | Admissions, altered types, universes, definitions and axiom dependencies |
| `python3 tests/verify_module.py` | Detecting altered axiom allowances and verifying a restored module |
| `python3 tests/fallback.py` | Rebuilding the original after a rejected trial |
| `python3 tests/layout.py` | Multiple source roots, import resolution and incremental profiles |
| `python3 tests/duplicates.py` | Independent copies of a theorem, including a hidden admission |
| `python3 tests/extensional.py` | Field-wise proofs and the axiom limit |
| `python3 tests/lifting.py` | A quotient law outside the GRH projects |
| `python3 tests/verify_tree.py` | Comparing a pair of projects and detecting a forged map |
| `python3 tests/checker_scope.py` | Independent checker coverage |
| `python3 tests/effects.py` | Dependencies of changed proofs and reuse of relocated build outputs |

The [release workflow](.github/workflows/release.yml) shows how the Linux
tests fit together. For a local check against the pinned Raft source and
a fresh importing Lake project, run
`python3 bench/recheck.py --work .work/recheck` with a new work directory.

## Check report changes

The Python suite independently checks the offline report's markup and
compares every series with its CSV row. It covers missing readings,
sample counts, minima, medians, maxima, units and release decisions.
To exercise every project, method and view in the Node test harness, run

```sh
python3 bench/report.py --out .work/report
node tests/report.mjs .work/report/ProofSpeed.html
```

The harness simulates the controls. For layout changes, also open
`ProofSpeed.html` offline and check long names, the small-screen table
and the evidence links.

## Add a transformation

[Source.lean](ProofSpeed/Source.lean) finds parsed bodies and records UTF-8
byte offsets. [optimize.py](proofspeed_cli/optimize.py) proposes source
edits. [plan.py](proofspeed_cli/plan.py) builds candidates, splits failed
batches and checks the combined edits. The [driver](proofspeed_cli/compiler.py)
then runs the independent checks, fresh measurements and package build.

Keep changes to proof search separate from changes to the [contract](docs/contract.md).
A proposal can be speculative. The verifier compares actual Lean expressions,
enforces each declaration’s own axiom allowance and can refuse the entire
trial. Exercise a valid example and a nearby failure case, including what
the downstream caller sees after fallback.

## Report an experiment

Keep all selected cases, including regressions. Label work on previously
examined proofs as development or follow-up work. The
[evaluation split](bench/SPLIT.md) and [measurement guide](docs/measurements.md)
explain the original comparisons, timers, memory units and cache conditions.
For a new result, keep the raw observations and regenerate the tables and
figures from them.

```sh
python3 bench/tables.py
python3 bench/project_tables.py
python3 bench/figure.py
python3 bench/report.py --out dist
node tests/report.mjs dist/ProofSpeed.html
```

Only the final report test needs Node.js. Exclude build caches, credentials,
private source files and unlicensed third-party material from submissions.

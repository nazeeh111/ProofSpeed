# Projective-space experiment

These are trusted input fragments for one theorem at a pinned revision. They
adapt the [readable](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/General/Geometry/ProjectiveSpace.lean#L324-L359)
and [compact](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/Geometry/ProjectiveSpace.lean#L224-L233)
proofs, copyright 2026 Anthropic, PBC, under [Apache 2.0](../../LICENSE).
See [readable notices](NOTICE.readable), [compact notices](NOTICE.compact)
and the upstream attribution files for the
[readable](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/ATTRIBUTION.md)
and [compact](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/ATTRIBUTION.md)
editions. Each GRH release package includes its own full attribution.

The compact source constructs a point, a localization map and a vector of
homogeneous coordinates in a single expression. The experiment asks whether
naming intermediate maps and proving coordinate equality separately avoids
repeated unfolding of membership and multiplication. Only the proof term
is replaced. This is a profile-guided manual proposal, separate from the
automatic held-out evaluation. A fragment is a candidate until its measured
checks pass.

## Pullback laws

The compact module also spends considerable time on four equality proofs.
[These terms](pullbacks.json) compare the two data fields of a line bundle
using extensionality, the preimage laws and associativity of composition.
For a Picard class they instead pick a representative and reuse the bundle
laws. They target the same four local names in
[LineBundles](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/General/Geometry/LineBundles.lean)
and the compact ProjectiveSpace module. They are manually authored inputs.
Each edition must pass its own independent contract and performance checks.
The two files package different material so their absolute timings have
different scopes.

## Combined and automatic tests

The combined experiment applies the coordinate proof and the four
pullback terms in the same compact source file and checks them together
over five fresh pairs. The two component results cannot be added.

The separate `ext` experiment uses the opt-in compiler pass on each module,
without a list of target names or a proof hint. The consumer checks the same
pullback theorems on both sides. The pass was designed after looking at these
modules. This is a development experiment outside the frozen holdout.

The later `lift` experiment runs both automatic passes in five pairs.
[Readable](grh-lift.diff) and [compact](grh-compact-lift.diff) both reuse
the existing representative laws inside the Picard class proofs. A separate
caller supplies the downstream check, after proposal generation.

The [coordinate change](grh-compact-geometry.diff) and the
[readable](grh-pullbacks.diff) and [compact](grh-compact-pullbacks.diff)
pullback changes apply at the checkout root of the pinned upstream revision.
[diffs.py](diffs.py) regenerates them and rejects any output whose bytes do
not match the recorded trial. The compiler obtains its own editable ranges
from the Lean parser.

## From trial to downstream check

The [case study](../../docs/grh.md) gives the source costs, trial decisions
and reproduction commands. The [five-term compact patch](grh-compact-combined.diff)
and [automatic readable patch](grh-lift.diff) have separate receipts. For
the latter, `rebuild.py` must find the same replacements again via the
compiler's own pass. The distributor adds an attribution comment and
requires matching compiled values and export SHA-256. The measured source
digest and distributed digest are recorded separately.

The archive always includes a source backup, changed-source diff and a map
for every declaration. The [import checks](../../results/imports/) recompile
the unedited file immediately above the target and require that its
declaration table and proof values still match. They use only the released
local sources plus the external Mathlib dependencies.

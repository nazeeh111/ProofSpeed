# Projective-space experiment

These are trusted input fragments for one theorem at a pinned revision. They
adapt the [readable](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/General/Geometry/ProjectiveSpace.lean#L324-L359)
and [compact](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/Geometry/ProjectiveSpace.lean#L224-L233)
proofs, copyright 2026 Anthropic, PBC, under [Apache 2.0](../../LICENSE).
See [readable notices](NOTICE.readable) and [compact notices](NOTICE.compact).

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

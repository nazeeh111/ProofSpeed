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

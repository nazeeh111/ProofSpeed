#!/usr/bin/env bash
# Run at the root of a fresh ProofSpeed checkout. Supply an empty working directory.
set -euo pipefail
folder=$1
mkdir -p "$folder"
bench/toolchain.sh 4.36.0 "$folder/lean"
export PATH="$folder/lean/bin:$PATH"
lake build proofspeedProbe ProofSpeed.Command
lake env lean tests/Command.lean
python3 bench/fetch.py lean4lean "$folder/lean4lean"
(cd "$folder/lean4lean" && lake build lean4lean)
echo "$folder/lean/bin" >> "$GITHUB_PATH"
echo "PROOFSPEED_LEAN4LEAN=$folder/lean4lean/.lake/build/bin/lean4lean" >> "$GITHUB_ENV"

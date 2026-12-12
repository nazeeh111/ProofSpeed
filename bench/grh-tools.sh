#!/usr/bin/env bash
# Prepare a clean 4.35.0 probe and pinned external dependencies for an Actions job.
set -euo pipefail
case "$1" in
  grh-compact|grh-compact-geometry|grh-compact-pullbacks|grh-compact-combined|grh-compact-ext|grh-compact-lift) edition=grh-compact ;;
  grh|grh-pullbacks|grh-ext|grh-lift) edition=grh ;;
  *) exit 2 ;;
esac
bench/toolchain.sh 4.35.0 "$RUNNER_TEMP/lean"
export PATH="$RUNNER_TEMP/lean/bin:$PATH"
echo "$RUNNER_TEMP/lean/bin" >> "$GITHUB_PATH"
mkdir -p "$RUNNER_TEMP/probe"
cp -R lakefile.toml lake-manifest.json ProofSpeed.lean ProofSpeed Main.lean "$RUNNER_TEMP/probe/"
echo leanprover/lean4:v4.35.0 > "$RUNNER_TEMP/probe/lean-toolchain"
(cd "$RUNNER_TEMP/probe" && lake build proofspeedProbe ProofSpeed.Command)
echo "PROOFSPEED_PROBE=$RUNNER_TEMP/probe/.lake/build/bin/proofspeedProbe" >> "$GITHUB_ENV"
if [[ "${2:-}" == --probe-only ]]; then exit 0; fi
python3 bench/fetch.py "$edition" "$RUNNER_TEMP/upstream" --lean 4.35.0
project="$RUNNER_TEMP/upstream/$edition"
echo "GRH_PROJECT=$project" >> "$GITHUB_ENV"
(cd "$project" && lake exe cache get)
python3 bench/fetch.py lean4lean "$RUNNER_TEMP/lean4lean" --lean 4.35.0
(cd "$RUNNER_TEMP/lean4lean" && lake build lean4lean)
echo "PROOFSPEED_LEAN4LEAN=$RUNNER_TEMP/lean4lean/.lake/build/bin/lean4lean" >> "$GITHUB_ENV"

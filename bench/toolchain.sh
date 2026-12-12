#!/usr/bin/env bash
# Install a checksummed official Linux release only inside the supplied directory.
set -euo pipefail
version=$1
home=$2
case "$version" in
  4.35.0) digest=7289597a44543246c9227b8cae501767e095ce17f6d448b95fc4a8dc97268f6d ;;
  4.36.0) digest=2b7ab1ed8b92d2e6abfaf41344823b510064dbc9c0260cac73eb496ab2dea6eb ;;
  *) echo "unsupported Lean version" >&2; exit 1 ;;
esac
mkdir -p "$home"
archive=$(mktemp "$home/dist.XXXXX")
trap 'rm -f "$archive"' EXIT
curl --fail --location --retry 3 --silent --show-error \
  "https://github.com/leanprover/lean4/releases/download/v$version/lean-$version-linux.tar.zst" -o "$archive"
echo "$digest  $archive" | sha256sum --check -
tar --use-compress-program=unzstd -xf "$archive" -C "$home" --strip-components 1
"$home/bin/lean" --version

#!/usr/bin/env bash
# Install a checksummed official release only inside the supplied directory.
set -euo pipefail
version=$1
home=$2
case "$(uname -s)/$(uname -m)" in
  Linux/x86_64) platform=linux ;;
  Darwin/arm64) platform=darwin_aarch64 ;;
  *) echo "unsupported platform" >&2; exit 1 ;;
esac
case "$version/$platform" in
  4.35.0/linux) digest=7289597a44543246c9227b8cae501767e095ce17f6d448b95fc4a8dc97268f6d ;;
  4.36.0/linux) digest=2b7ab1ed8b92d2e6abfaf41344823b510064dbc9c0260cac73eb496ab2dea6eb ;;
  4.35.0/darwin_aarch64) digest=c0c6f34f35ba1dcc5c4a5fd106fefab9eb5e8469712624dd2c868d51b63177c2 ;;
  4.36.0/darwin_aarch64) digest=49acada8749ad1343eff1224a3d2510ac61ed53363d37b5e738e8c587e7deabd ;;
  *) echo "unsupported Lean version" >&2; exit 1 ;;
esac
mkdir -p "$home"
archive=$(mktemp "$home/dist.XXXXXXXX")
trap 'rm -f "$archive"' EXIT
curl --fail --location --retry 3 --silent --show-error \
  "https://github.com/leanprover/lean4/releases/download/v$version/lean-$version-$platform.tar.zst" -o "$archive"
if [[ "$platform" == linux ]]; then
  echo "$digest  $archive" | sha256sum --check -
  tar --use-compress-program=unzstd -xf "$archive" -C "$home" --strip-components 1
else
  echo "$digest  $archive" | shasum -a 256 -c -
  unzstd -c "$archive" | tar -xf - -C "$home" --strip-components 1
fi
"$home/bin/lean" --version

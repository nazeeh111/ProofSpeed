#!/usr/bin/env bash
# Only for a single-use GitHub Linux VM. Never change persistent system settings.
set -euo pipefail
if ! [[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted && "${RUNNER_OS:-}" == Linux ]]; then
  echo "Requires a disposable GitHub-hosted Linux runner" >&2
  exit 2
fi
umask 077
free -b
df -h "$RUNNER_TEMP"
for file in /sys/fs/cgroup/memory.{max,swap.max}; do
  if [[ -r "$file" ]]; then echo "$file $(cat "$file")"; fi
done
# Leave 4 GiB for object restoration, report files, and the OS. Use real
# allocated blocks even if the temporary filesystem supports sparse files.
free_mib=$(df -BM --output=avail "$RUNNER_TEMP" | tail -1 | tr -cd '0-9')
extra=$((free_mib - 4096))
if ((extra > 24576)); then extra=24576; fi
if ((extra >= 1024)); then
  swap=$(mktemp "$RUNNER_TEMP/proofspeed.XXXXXXXX")
  dd if=/dev/zero of="$swap" bs=1M count="$extra" status=none
  /usr/sbin/mkswap "$swap"
  sudo -n /usr/sbin/swapon "$swap"
fi
free -b

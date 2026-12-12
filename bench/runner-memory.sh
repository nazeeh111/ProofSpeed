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
# Prefer compressed pages to disk I/O if the image provides zram. Use a
# newly allocated device on the disposable runner and keep file swap as
# overflow. No changes to the Lean runtime or checker binary are needed.
if [[ -x /usr/sbin/zramctl ]] && sudo -n /usr/sbin/modprobe zram; then
  if device=$(sudo -n /usr/sbin/zramctl --find --size 24G --algorithm zstd); then
    if [[ "$device" =~ ^/dev/zram[0-9]+$ ]]; then
      sudo -n /usr/sbin/mkswap "$device"
      sudo -n /usr/sbin/swapon -p 100 "$device"
    fi
  fi
fi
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

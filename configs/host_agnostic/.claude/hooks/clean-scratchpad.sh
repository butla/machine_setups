#!/usr/bin/env bash
# Limits the scratchpad that a Claude Code session leaves behind to 100 MB. `/tmp` is in RAM (tmpfs).
# On SessionEnd, removes the largest top-level files and directories of the session's scratchpad,
# until the rest fits in the limit. Small files (notes, logs) stay for `claude --resume`.
set -euo pipefail
shopt -s dotglob nullglob

limit_kib=$((100 * 1024))
dir=$(jq -r '.scratchpad_dir // empty')
[[ $dir == /tmp/claude-*/scratchpad && -d $dir ]] || exit 0
[ -n "$(ls -A "$dir")" ] || exit 0

size_kib() { { du -sk "$dir" 2>/dev/null || true; } | cut -f1; }

{ du -sk0 -- "$dir"/* 2>/dev/null || true; } | sort -zrn | cut -zf2- | while IFS= read -rd '' path; do
  [ "$(size_kib)" -gt "$limit_kib" ] || break
  # Some caches (e.g. Go modules) have read-only directories. Files that a container made as root stay.
  chmod -R u+w -- "$path" 2>/dev/null || true
  rm -rf -- "$path" 2>/dev/null || true
done

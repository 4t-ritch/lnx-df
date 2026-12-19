#!/usr/bin/env bash
# Cicla entre los workspaces del monitor en foco (wrap local por monitor:
# workspaces 1 <-> 10).
# Uso: ws-cycle.sh next|prev
set -euo pipefail
dir="${1:-next}"

first=1
last=$((first + 9))

cur="$(hyprctl activeworkspace -j | jq -r '.id')"
if ! [[ "$cur" =~ ^[0-9]+$ ]] || [ "$cur" -lt "$first" ] || [ "$cur" -gt "$last" ]; then
  exit 0
fi

if [ "$dir" = "prev" ]; then
  rel=$((cur - 1 < first ? last : cur - 1))
else
  rel=$((cur + 1 > last ? first : cur + 1))
fi
hyprctl dispatch "hl.dsp.focus({workspace=$rel})"

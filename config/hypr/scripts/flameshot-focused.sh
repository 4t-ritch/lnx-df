#!/usr/bin/env bash
# Capture the focused monitor with flameshot without a monitor prompt.
# Falls back to interactive gui when detection fails.
set -euo pipefail

fallback() {
  exec flameshot gui
}

command -v jq >/dev/null 2>&1 || fallback
command -v flameshot >/dev/null 2>&1 || fallback

if [ -n "${NIRI_SOCKET:-}" ]; then
  focused="$(niri msg -j focused-output 2>/dev/null | jq -r '.name')" || fallback
  monitors_json="$(niri msg -j outputs 2>/dev/null | jq --arg focused "$focused" \
    '[.[] | select(.logical) | {x: .logical.x, y: .logical.y, focused: (.name == $focused)}]')" || fallback
else
  monitors_json="$(hyprctl monitors -j 2>/dev/null)" || fallback
fi

# Index of the focused monitor sorted by x then y, matching Qt screen order.
num="$(printf '%s' "$monitors_json" | jq -r '[sort_by(.x, .y) | to_entries[] | select(.value.focused == true) | .key][0] // empty' 2>/dev/null)" || fallback

if [ -z "${num:-}" ] || [ "$num" = "null" ]; then
  fallback
fi

if ! [[ "$num" =~ ^[0-9]+$ ]]; then
  fallback
fi

exec flameshot screen -n "$num" --edit || fallback

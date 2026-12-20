#!/usr/bin/env bash
# Control the active media player: the one playing, or else the last one used.
# Usage: media.sh prev|next|play-pause
set -uo pipefail

# playerctld, started with the session, keeps this list ordered by latest activity.
mapfile -t players < <(playerctl -l 2>/dev/null)
[ "${#players[@]}" -gt 0 ] || exit 0

player="${players[0]}"
for candidate in "${players[@]}"; do
  if [ "$(playerctl -p "$candidate" status 2>/dev/null)" = Playing ]; then
    player="$candidate"
    break
  fi
done

case "${1:-}" in
  prev)
    # Restart the track, or go to the previous one when near its start.
    position="$(playerctl -p "$player" position 2>/dev/null | cut -d. -f1)"
    if [ "${position:-0}" -gt 3 ] && playerctl -p "$player" position 0 2>/dev/null; then
      exit 0
    fi
    playerctl -p "$player" previous
    ;;
  next | play-pause) playerctl -p "$player" "$1" ;;
  *)
    echo "usage: media.sh prev|next|play-pause" >&2
    exit 2
    ;;
esac

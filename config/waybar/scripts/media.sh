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

# Tell the on-screen notice, starting it on first use.
show_osd() {
  local fifo="${XDG_RUNTIME_DIR:-/tmp}/media-osd-${WAYLAND_DISPLAY:-none}"
  if [ -p "$fifo" ] && ! flock -n "$fifo.lock" true; then
    printf '%s %s\n' "$1" "$player" 1<>"$fifo"
  else
    setsid -f "${MEDIA_OSD:-$(dirname "$0")/media-osd.py}" "$fifo" "$1" "$player" >/dev/null 2>&1
  fi
}

case "${1:-}" in
  prev)
    # Restart the track, or go to the previous one when near its start.
    position="$(playerctl -p "$player" position 2>/dev/null | cut -d. -f1)"
    if [ "${position:-0}" -le 3 ] || ! playerctl -p "$player" position 0 2>/dev/null; then
      playerctl -p "$player" previous || exit 1
    fi
    show_osd prev
    ;;
  next)
    playerctl -p "$player" next || exit 1
    show_osd next
    ;;
  play-pause)
    # Players may take a moment to report the new state, so derive it from the old one.
    state=play
    [ "$(playerctl -p "$player" status 2>/dev/null)" != Playing ] || state=pause
    playerctl -p "$player" play-pause || exit 1
    show_osd "$state"
    ;;
  *)
    echo "usage: media.sh prev|next|play-pause" >&2
    exit 2
    ;;
esac

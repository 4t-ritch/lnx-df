#!/usr/bin/env bash
# Refresh the media modules as soon as ketai's status, track or cover changes.
# Every bar runs this module; the lock keeps a single watcher for all of them.
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/waybar-media-watch.lock"
flock -n 9 || exec sleep infinity
playerctl -p ketai --follow metadata --format '{{status}} {{title}} {{mpris:artUrl}}' 2>/dev/null |
  while read -r _; do pkill -RTMIN+8 -x waybar; done

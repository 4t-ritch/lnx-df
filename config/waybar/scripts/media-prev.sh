#!/usr/bin/env bash
# Restart the current track, or go to the previous one when near its start.
pos=$(playerctl -p ketai position 2>/dev/null | cut -d. -f1)
if [ "${pos:-0}" -gt 3 ]; then
  playerctl -p ketai position 0
else
  playerctl -p ketai previous
fi

#!/usr/bin/env bash
# Show a blurred copy of the wallpaper behind the workspaces in the overview.
# Usage: backdrop.sh [image]   (defaults to the current wallpaper)
set -euo pipefail

namespace="backdrop"
# awww mistakes HOMEBREW_PREFIX for HOME, so name the cache explicitly.
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"
cache_dir="$XDG_CACHE_HOME/niri-backdrop"

current_wallpaper() {
  awww query 2>/dev/null | sed -n 's/.*currently displaying: image: //p' | head -n 1
}

wait_for() {
  for _ in $(seq 50); do
    "$@" && return 0
    sleep 0.1
  done
  return 1
}

image="${1:-}"
if [ -z "$image" ]; then
  # At login the main daemon may still be restoring its wallpaper.
  has_wallpaper() { image="$(current_wallpaper)"; [ -n "$image" ]; }
  wait_for has_wallpaper || exit 0
fi

key="$(printf '%s %s' "$image" "$(stat -c %Y "$image")" | sha256sum | cut -c1-16)"
blurred="$cache_dir/$key.png"
if [ ! -f "$blurred" ]; then
  mkdir -p "$cache_dir"
  # Blurring a small copy is fast, and upscaling it is not noticeable.
  magick "${image}[0]" -resize '960x540^' -gravity center -extent 960x540 \
    -blur 0x8 "$blurred.tmp.png"
  mv "$blurred.tmp.png" "$blurred"
fi

if ! awww query --namespace "$namespace" >/dev/null 2>&1; then
  # With its own cache it restores the image on a monitor that comes back.
  XDG_CACHE_HOME="$cache_dir" setsid awww-daemon --namespace "$namespace" >/dev/null 2>&1 &
  wait_for awww query --namespace "$namespace" >/dev/null 2>&1
fi
# Keep this image out of the cache the main wallpaper is restored from.
XDG_CACHE_HOME="$cache_dir" awww img --namespace "$namespace" --transition-type fade --transition-duration 0.7 "$blurred"

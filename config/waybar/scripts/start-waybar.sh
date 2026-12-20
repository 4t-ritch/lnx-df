#!/usr/bin/env bash
set -euo pipefail

# Waybar needs to own org.kde.StatusNotifierWatcher for tray icons.
# kded6 can grab that name first in this setup, but it does not expose the
# /StatusNotifierWatcher object Waybar expects, so Steam/Vesktop tray icons
# silently disappear. Quit kded6 before starting Waybar so Waybar becomes the
# watcher.
# kded6 is D-Bus activated again later and loads its tray watcher on demand
# (autoload=false does not stop it), taking the name back on every Waybar
# reload. Mask its D-Bus activation for this user; Plasma is not used here.
mask="${XDG_DATA_HOME:-$HOME/.local/share}/dbus-1/services/org.kde.kded6.service"
if [ ! -f "$mask" ]; then
  mkdir -p "$(dirname "$mask")"
  printf '[D-BUS Service]\nName=org.kde.kded6\nExec=/bin/false\n' >"$mask"
  busctl --user call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig >/dev/null 2>&1 || true
fi
kquitapp6 kded6 >/dev/null 2>&1 || pkill kded6 >/dev/null 2>&1 || true

# Network and Bluetooth are handled by dedicated Waybar modules. If their
# desktop applets are running, they duplicate icons inside the tray and make the
# bar noisy. Keep the tray for real app icons like Vesktop/Steam only.
systemctl --user stop app-blueman@autostart.service >/dev/null 2>&1 || true
pkill -x nm-applet >/dev/null 2>&1 || true
pkill -x blueman-applet >/dev/null 2>&1 || true
pkill -x blueman-tray >/dev/null 2>&1 || true

if [ -n "${NIRI_SOCKET:-}" ]; then
  config="${XDG_RUNTIME_DIR:-/tmp}/waybar-niri.json"
  jq --slurpfile outputs <(niri msg -j outputs) -f "$HOME/.config/niri/waybar.jq" "$HOME/.config/waybar/config.jsonc" >"$config"
  exec waybar -c "$config" -s "$HOME/.config/niri/waybar.css"
fi

exec waybar

#!/usr/bin/env bash
# Send copy, cut or paste to the focused window. niri has no send_shortcut, so use wtype.
# Usage: send-shortcut.sh copy|cut|paste
set -euo pipefail

case "${1:-}" in
  copy) key=c ;;
  cut) key=x ;;
  paste) key=v ;;
  *) echo "Usage: send-shortcut.sh copy|cut|paste" >&2; exit 1 ;;
esac

if ! command -v wtype >/dev/null 2>&1; then
  notify-send "Clipboard shortcuts" "Install wtype to use Super+C, Super+X and Super+V in niri"
  exit 1
fi

mods=(-M ctrl)
if [ "$key" != x ]; then
  case "$(niri msg -j focused-window | jq -r '.app_id // ""')" in
    kitty | Alacritty | foot | org.wezfurlong.wezterm | com.mitchellh.ghostty) mods+=(-M shift) ;;
  esac
fi
exec wtype "${mods[@]}" -k "$key"

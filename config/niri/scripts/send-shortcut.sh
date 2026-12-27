#!/usr/bin/env bash
# Send a common Ctrl shortcut to the focused window. niri has no send_shortcut, so use wtype.
# Usage: send-shortcut.sh copy|cut|paste|undo|redo|new-tab|close-tab|select-all|reload
set -euo pipefail

case "${1:-}" in
  copy) key=c ;;
  cut) key=x ;;
  paste) key=v ;;
  undo) key=z ;;
  redo) key=y ;;
  new-tab) key=t ;;
  close-tab) key=w ;;
  select-all) key=a ;;
  reload) key=r ;;
  *) echo "Usage: send-shortcut.sh copy|cut|paste|undo|redo|new-tab|close-tab|select-all|reload" >&2; exit 1 ;;
esac

if ! command -v wtype >/dev/null 2>&1; then
  notify-send "Clipboard shortcuts" "Install wtype to use the Super and Alt editing shortcuts in niri"
  exit 1
fi

# True when the clipboard offers an image and no plain text.
clipboard_is_image() {
  local types
  types=$(wl-paste --list-types 2>/dev/null) || return 1
  grep -q '^image/' <<<"$types" && ! grep -Eq '^(text/plain|UTF8_STRING|STRING|TEXT)' <<<"$types"
}

mods=(-M ctrl)
if [ "$key" != x ]; then
  case "$(niri msg -j focused-window | jq -r '.app_id // ""')" in
    kitty | Alacritty | foot | org.wezfurlong.wezterm | com.mitchellh.ghostty)
      # Ctrl+Z would suspend the running program, and kitty has no select all or reload.
      case "$key" in z | y | a | r) exit 0 ;; esac
      # Terminals only paste text. Programs such as Claude Code read images themselves on Ctrl+V.
      if [ "$key" != v ] || ! clipboard_is_image; then
        mods+=(-M shift)
      fi
      ;;
  esac
fi
exec wtype "${mods[@]}" -k "$key"

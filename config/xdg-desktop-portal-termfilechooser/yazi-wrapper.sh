#!/usr/bin/env sh
# Invoked by xdg-desktop-portal-termfilechooser; see xdg-desktop-portal-termfilechooser(5).
# Arguments: multiple directory save path out debug TERMCMD...
multiple="$1"
directory="$2"
save="$3"
path="$4"
out="$5"
debug="$6"
shift 6

set -e
[ "$debug" = 1 ] && set -x

# Refresh the g-prefixed jumps from the GTK bookmarks before every pick.
python3 "$(dirname "$(readlink -f "$0")")/../yazi/bookmarks-keymap.py" || true

if [ "$directory" = "1" ]; then
    "$@" yazi --chooser-file="$out" --cwd-file="$out.1" "$path"
    if [ ! -s "$out" ] && [ -s "$out.1" ]; then
        cat "$out.1" >"$out"
    fi
    rm -f "$out.1"
else
    "$@" yazi --chooser-file="$out" "$path"
fi

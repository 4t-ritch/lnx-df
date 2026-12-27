# niri session

Mirrors the Hyprland session in `config/hypr/hyprland.lua`. Pick either one on the
login screen.

- `base.kdl`: look, rules and keybindings.
- `autostart.kdl`: session daemons, kept apart so `base.kdl` can run in a nested window.
- `scripts/`: features niri lacks (workspace swapping, PiP resizing, copy/paste shortcuts) and the
  blurred overview backdrop (`backdrop.sh`, needs ImageMagick).
- `waybar.jq`, `waybar.css`: adapt the shared Waybar config to niri at startup.

Requires `wtype` for `Super+C`, `Super+X` and `Super+V`. The cursor theme must be
reachable from `~/.icons`, because niri does not search `~/.local/share/icons`.

In a terminal, `Super+V` sends `Ctrl+Shift+V` for text and `Ctrl+V` when the clipboard only
holds an image, so Claude Code can attach it.

## Swapping workspaces

`Super+Ctrl+N` exchanges the focused workspace with workspace N, windows and number
included, and keeps focus on it. It only works between workspaces of the same monitor.

## Overview keys

In the overview, `H`, `J`, `K` and `L` move like the arrow keys. niri has no bindings that
apply only there, so `scripts/overview-keys.py` takes the keyboard while it is open. It
needs `gtk-layer-shell`.

niri always keeps an empty workspace at the end. `Super+scroll` does not enter it past the
fifth.

## Changing the monitor cable

niri moves the workspaces by itself. It leaves the monitor unnamed if both cables were
plugged in at once, so `base.kdl` repeats its settings for the `DP-2` and `HDMI-A-1`
connectors: keep the three blocks equal. Waybar shows on every monitor.

## Screen sharing

Goes through `xdg-desktop-portal-gnome`. Link its preferences once:

```sh
ln -s ~/dotfiles/config/xdg-desktop-portal/niri-portals.conf ~/.config/xdg-desktop-portal/
```

## Checks

```sh
niri validate -c config/niri/config.kdl
python3 -m unittest discover -s config/niri/tests
niri -c config/niri/base.kdl  # nested test window
```

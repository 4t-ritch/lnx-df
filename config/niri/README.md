# niri session

Mirrors the Hyprland session in `config/hypr/hyprland.lua`. Pick either one on the
login screen.

- `base.kdl`: look, rules and keybindings.
- `autostart.kdl`: session daemons, kept apart so `base.kdl` can run in a nested window.
- `scripts/`: features niri lacks (scratchpad, PiP resizing, copy/paste shortcuts) and the
  blurred overview backdrop (`backdrop.sh`, needs ImageMagick).
- `waybar.jq`, `waybar.css`: adapt the shared Waybar config to niri at startup.

Requires `wtype` for `Super+C`, `Super+X` and `Super+V`. The cursor theme must be
reachable from `~/.icons`, because niri does not search `~/.local/share/icons`.

## Swapping workspaces

`Super+Ctrl+N` exchanges the focused workspace with workspace N, windows and number
included, and keeps focus on it. It only works between workspaces of the same monitor.

## Overview keys

In the overview, `H`, `J`, `K` and `L` move like the arrow keys. niri has no bindings that
apply only there, so `scripts/overview-keys.py` takes the keyboard while it is open. It
needs `gtk-layer-shell`.

niri always keeps an empty workspace at the end. `Super+scroll` does not enter it past the
fifth.

## Scratchpad

niri cannot hide windows, so the scratchpad keeps them on a virtual monitor (`vkms`). It
exists only while niri runs. Install its system parts once:

```sh
sudo config/niri/system/install.sh "$USER"
```

Without it the scratchpad still works, but shows up as a row in the overview.

`scripts/scratchpad-shade.py` dims and blurs everything behind the open scratchpad. New
windows join it, and switching workspace closes it. The shade steps aside while a
scratchpad window is maximized or fullscreen.

## Screen sharing

Goes through `xdg-desktop-portal-gnome`. Link its preferences once:

```sh
ln -s ~/dotfiles/config/xdg-desktop-portal/niri-portals.conf ~/.config/xdg-desktop-portal/
```

In the picker, the small "Unknown" display is the scratchpad's hidden monitor. Do not share
it: it shows the hidden windows. The browser's "is sharing your screen" bar is sent there
too, so stop sharing from the page itself.

## Checks

```sh
niri validate -c config/niri/config.kdl
python3 -m unittest discover -s config/niri/tests
niri -c config/niri/base.kdl  # nested test window
```

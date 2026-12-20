# niri session

Mirrors the Hyprland session in `config/hypr/hyprland.lua`. Pick either one on the
login screen.

- `base.kdl`: look, rules and keybindings.
- `autostart.kdl`: session daemons, kept apart so `base.kdl` can run in a nested window.
- `scripts/`: features niri lacks (scratchpad, PiP resizing, copy/paste shortcuts).
- `waybar.jq`, `waybar.css`: adapt the shared Waybar config to niri at startup.

Requires `wtype` for `Super+C`, `Super+X` and `Super+V`. The cursor theme must be
reachable from `~/.icons`, because niri does not search `~/.local/share/icons`.

## Checks

```sh
niri validate -c config/niri/config.kdl
python3 -m unittest discover -s config/niri/tests
niri -c config/niri/base.kdl  # nested test window
```

# Adapt config/waybar/config.jsonc to niri, so both sessions share one bar definition.
# $outputs is `niri msg -j outputs`. Waybar sees other monitor descriptions under niri
# than under Hyprland, so they are replaced with connector names.
def connector:
  . as $wanted
  | first($outputs[0][] | select("\(.make) \(.model) \(.serial // "")" == $wanted) | .name) // $wanted;

map(
  (if .output then .output |= (if type == "array" then map(connector) else connector end) else . end)
  |
  .["modules-left"] |= map(if . == "hyprland/workspaces" then "niri/workspaces" else . end)
  | .["niri/workspaces"] = {
      "all-outputs": false,
      "format": "{value}",
      "on-scroll-up": "niri msg action focus-workspace-up",
      "on-scroll-down": "niri msg action focus-workspace-down"
    }
  | del(.["hyprland/workspaces"], .["hyprland/window"])
)

# Adapt config/waybar/config.jsonc to niri, so both sessions share one bar definition.
# Every monitor gets the bar, so it survives a change of cable.
map(
  del(.output)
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

# Brave shortcuts

Brave rewrites its `Preferences` file and keeps private data in it, so it is not symlinked.
`shortcuts.json` holds only the custom shortcuts, and a script merges them into every profile
of the Brave Flatpak. `install.sh` runs it with the `dotfiles` component.

```bash
config/brave/apply-shortcuts.py --check  # show which profiles differ
config/brave/apply-shortcuts.py          # apply; close Brave first
python3 -m unittest discover -s config/brave/tests
```

| Shortcut | Action |
|---|---|
| Alt+D | Duplicate tab (Ctrl+L still focuses the address bar) |

## Add a shortcut

1. Set it in `brave://settings/system/shortcuts`.
2. Find its command number under `brave.accelerators` in the profile's `Preferences`.
3. Add that number to `shortcuts.json` with its full list of `keys`. `name` is only a label.

A key listed here is removed from any other command. Deleting an entry does not restore Brave's
default; reset it from the settings page.

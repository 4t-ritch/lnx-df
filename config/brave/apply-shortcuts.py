#!/usr/bin/env python3
"""Apply shortcuts.json to every profile of the Brave Flatpak. Brave must be closed.

--check  list the profiles that differ, without writing
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SHORTCUTS = Path(__file__).resolve().with_name("shortcuts.json")
PROFILES = Path.home() / ".var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser"


def merge(current, wanted):
    """Give each wanted command exactly its keys, taking them from any other command."""
    taken = {key for shortcut in wanted.values() for key in shortcut["keys"]}
    merged = {command: [key for key in keys if key not in taken] for command, keys in current.items()}
    merged.update({command: shortcut["keys"] for command, shortcut in wanted.items()})
    return merged


def is_running():
    return subprocess.run(["pgrep", "-x", "brave"], stdout=subprocess.DEVNULL).returncode == 0


def replace(path, data):
    """Write through a temporary file, so a failure never leaves half a profile."""
    temporary = path.with_name("Preferences.dotfiles-tmp")
    shutil.copy2(path, temporary)
    temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(temporary, path)


def main():
    check = "--check" in sys.argv[1:]
    if not check and is_running():
        sys.exit("Close Brave first: it overwrites its preferences while it runs.")
    wanted = json.loads(SHORTCUTS.read_text(encoding="utf-8"))
    paths = [PROFILES / "Default/Preferences", *sorted(PROFILES.glob("Profile */Preferences"))]
    paths = [path for path in paths if path.is_file()]
    if not paths:
        sys.exit(f"No Brave profiles in {PROFILES}")
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        label = f"{path.parent.name} ({data.get('profile', {}).get('name', '?')})"
        current = data.get("brave", {}).get("accelerators")
        if not current:
            print(f"{label}: skipped, open it once in Brave first")
            continue
        merged = merge(current, wanted)
        if merged == current:
            print(f"{label}: up to date")
        elif check:
            print(f"{label}: differs")
        else:
            data["brave"]["accelerators"] = merged
            replace(path, data)
            print(f"{label}: updated")


if __name__ == "__main__":
    main()

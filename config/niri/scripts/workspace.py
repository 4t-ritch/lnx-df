#!/usr/bin/env python3
"""Workspace helpers that niri has no native action for.

focus N / move N  act on the Nth workspace
swap N            exchange the focused workspace with workspace N on the same monitor
next-monitor      focus the next monitor
"""
import fcntl
import os
import sys

from niri_ipc import action, request

FIXED = 5  # Workspaces that are useful even when empty.


def regular_workspaces(workspaces, output):
    """Return an output's workspaces in order."""
    return sorted((w for w in workspaces if w["output"] == output), key=lambda w: w["idx"])


def nth_workspace(workspaces, output, number):
    """Return the Nth workspace, or the last one when there are fewer."""
    regular = regular_workspaces(workspaces, output)
    return regular[min(number, len(regular)) - 1]


def by_id(workspace):
    return {"Id": workspace["id"]}


def focused(workspaces):
    return next(w for w in workspaces if w["is_focused"])


def workspace_below(workspaces, here):
    """Return the workspace below, or None if it is only niri's spare empty one."""
    regular = regular_workspaces(workspaces, here["output"])
    for position, space in enumerate(regular, start=1):
        if space["idx"] > here["idx"]:
            usable = position <= FIXED or space["active_window_id"] is not None
            return space if usable else None
    return None


def swap_target(workspaces, output, number):
    """Return what Super+number opens: the workspace with that name, or else the Nth."""
    named = next((w for w in workspaces if w["name"] == str(number)), None)
    return named or nth_workspace(workspaces, output, number)


def rename(workspace, name):
    if name is None:
        action("UnsetWorkspaceName", reference=by_id(workspace))
    else:
        action("SetWorkspaceName", name=name, workspace=by_id(workspace))


def swap(here, there):
    """Exchange positions and names, so that the number keys follow the new order."""
    if here["id"] == there["id"] or here["output"] != there["output"]:
        return
    # Names are unique, and niri drops empty workspaces without one, so both keep a
    # temporary name until they are in place.
    for workspace in (here, there):
        rename(workspace, f"swap-{workspace['id']}")
    low, high = sorted((here, there), key=lambda w: w["idx"])
    action("MoveWorkspaceToIndex", index=low["idx"], reference=by_id(high))
    action("MoveWorkspaceToIndex", index=high["idx"], reference=by_id(low))
    rename(here, there["name"])
    rename(there, here["name"])


def next_output(outputs, current):
    """Return the monitor after the current one, from left to right."""
    visible = [o for o in outputs.values() if o["logical"]]
    visible.sort(key=lambda o: (o["logical"]["x"], o["logical"]["y"]))
    names = [o["name"] for o in visible]
    return names[(names.index(current) + 1) % len(names)] if current in names else names[0]


def main(argv):
    if argv == ["next-monitor"]:
        target = next_output(request("Outputs"), focused(request("Workspaces"))["output"])
        action("FocusMonitor", output=target)
        return
    if len(argv) != 2 or argv[0] not in ("focus", "move", "swap") or not argv[1].isdigit() or int(argv[1]) < 1:
        sys.exit("Usage: workspace.py focus N | move N | swap N | next-monitor")
    command, number = argv[0], int(argv[1])
    # One at a time: a swap takes several steps, and a held key would overlap them.
    with open(os.environ["NIRI_SOCKET"] + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        workspaces = request("Workspaces")
        here = focused(workspaces)
        if command == "swap":
            swap(here, swap_target(workspaces, here["output"], number))
            return
        target = by_id(nth_workspace(workspaces, here["output"], number))
        if command == "focus":
            action("FocusWorkspace", reference=target)
        else:
            action("MoveWindowToWorkspace", window_id=None, reference=target, focus=True)


if __name__ == "__main__":
    main(sys.argv[1:])

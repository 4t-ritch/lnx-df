#!/usr/bin/env python3
"""Workspace helpers that niri has no native action for.

focus N / move N  act on the Nth workspace, not counting the scratchpad
swap N            exchange the focused workspace with workspace N on the same monitor
scratchpad        show the scratchpad windows over the current workspace, or hide them
next-monitor      focus the next monitor, skipping the hidden one
stash / unstash   add the focused window to the scratchpad / take it out

niri cannot hide windows, so they wait on HIDDEN_OUTPUT, a virtual monitor. Without it they
wait on a workspace that Waybar skips, but that the overview still draws.
"""
import sys

from niri_ipc import action, request
from scratchpad_state import load_members, locked, save_members

SCRATCHPAD = "magic"
HIDDEN_OUTPUT = "Virtual-1"
SHADE = "niri-scratchpad-shade"  # App id of scratchpad-shade.py.
MARGIN = 40
GAP = 8
BAR_HEIGHT = 30
FIXED = 5  # Workspaces that are useful even when empty.


def regular_workspaces(workspaces, output):
    """Return an output's workspaces in order, without the scratchpad."""
    return sorted(
        (w for w in workspaces if w["output"] == output and w["name"] != SCRATCHPAD),
        key=lambda w: w["idx"],
    )


def nth_workspace(workspaces, output, number):
    """Return the Nth regular workspace, or the last one when there are fewer."""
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
    if SCRATCHPAD in (here["name"], there["name"]):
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


def storage(workspaces):
    """Return the workspace that keeps hidden windows, if there is one."""
    hidden = [w for w in workspaces if w["output"] == HIDDEN_OUTPUT]
    if hidden:
        return next((w for w in hidden if w["is_active"]), hidden[0])
    return next((w for w in workspaces if w["name"] == SCRATCHPAD), None)


def create_storage(workspaces, output):
    # niri always keeps one empty workspace at the end.
    spare = regular_workspaces(workspaces, output)[-1]
    action("SetWorkspaceName", name=SCRATCHPAD, workspace=by_id(spare))
    return spare


def drop_storage_if_empty():
    """Forget the fallback workspace once empty, so it leaves no row in the overview."""
    pad = next((w for w in request("Workspaces") if w["name"] == SCRATCHPAD), None)
    if pad and not any(w["workspace_id"] == pad["id"] for w in request("Windows")):
        action("UnsetWorkspaceName", reference=by_id(pad))


def layout(count, area):
    """Split the screen below the bar into side-by-side (x, y, width, height) boxes."""
    width, height = area[0] - 2 * MARGIN, area[1] - BAR_HEIGHT - 2 * MARGIN
    each = (width - GAP * (count - 1)) // count
    return [(MARGIN + i * (each + GAP), MARGIN, each, height) for i in range(count)]


def find_shade(windows):
    return next((w for w in windows if w["app_id"] == SHADE), None)


def place(window_id, workspace, box):
    x, y, width, height = box
    action("MoveWindowToFloating", id=window_id)
    action("MoveWindowToWorkspace", window_id=window_id, reference=by_id(workspace), focus=False)
    action("SetWindowWidth", id=window_id, change={"SetFixed": width})
    action("SetWindowHeight", id=window_id, change={"SetFixed": height})
    action("MoveFloatingWindow", id=window_id, x={"SetFixed": x}, y={"SetFixed": y})


def show(ids, workspace):
    """Open the scratchpad over the given workspace and focus its last window."""
    area = request("FocusedOutput")["logical"]
    size = area["width"], area["height"]
    shade = find_shade(request("Windows"))
    if shade and shade["workspace_id"] != workspace["id"]:
        # Goes first, so that it stays below the scratchpad windows.
        place(shade["id"], workspace, (0, 0, size[0], size[1] - BAR_HEIGHT))
    for window_id, box in zip(ids, layout(len(ids), size)):
        place(window_id, workspace, box)
        # Focusing raises the window, in case it was already there and below the shade.
        action("FocusWindow", id=window_id)
    drop_storage_if_empty()


def hide(ids, workspaces, output):
    pad = storage(workspaces) or create_storage(workspaces, output)
    shade = find_shade(request("Windows"))
    for window_id in [*ids, *([shade["id"]] if shade else [])]:
        action("MoveWindowToWorkspace", window_id=window_id, reference=by_id(pad), focus=False)


def alive_members(windows):
    alive = {w["id"] for w in windows}
    return {i: width for i, width in load_members().items() if i in alive}


def toggle(workspaces):
    here = focused(workspaces)
    windows = {w["id"]: w for w in request("Windows")}
    members = alive_members(windows.values())
    save_members(members)
    if not members:
        return
    # Only one of them is here while it is maximized.
    if any(windows[i]["workspace_id"] == here["id"] for i in members):
        hide(list(members), workspaces, here["output"])
    else:
        show(list(members), here)


def add(window, workspaces):
    members = alive_members(request("Windows"))
    if window["id"] in members or window["app_id"] == SHADE:
        return
    width = window["layout"]["window_size"][0]
    members[window["id"]] = None if window["is_floating"] else width
    save_members(members)
    show(list(members), focused(workspaces))


def stash(workspaces):
    window = request("FocusedWindow")
    if window:
        add(window, workspaces)


def unstash(workspaces):
    window = request("FocusedWindow")
    members = load_members()
    if not window or window["id"] not in members:
        return
    width = members.pop(window["id"])
    save_members(members)
    # Close the scratchpad, or its shade would cover the window.
    hide(list(members), workspaces, focused(workspaces)["output"])
    if width:
        action("MoveWindowToTiling", id=window["id"])
        action("SetColumnWidth", change={"SetFixed": width})
    action("FocusWindow", id=window["id"])
    drop_storage_if_empty()


def next_output(outputs, current):
    """Return the monitor after the current one, from left to right."""
    visible = [o for o in outputs.values() if o["logical"] and o["name"] != HIDDEN_OUTPUT]
    visible.sort(key=lambda o: (o["logical"]["x"], o["logical"]["y"]))
    names = [o["name"] for o in visible]
    return names[(names.index(current) + 1) % len(names)] if current in names else names[0]


def leave_hidden_output(workspaces):
    """Return focus to a visible monitor if it ended up on the hidden one."""
    if focused(workspaces)["output"] != HIDDEN_OUTPUT:
        return workspaces
    action("FocusMonitor", output=next_output(request("Outputs"), HIDDEN_OUTPUT))
    return request("Workspaces")


@locked
def main(argv):
    workspaces = leave_hidden_output(request("Workspaces"))
    if argv == ["scratchpad"]:
        toggle(workspaces)
    elif argv == ["next-monitor"]:
        target = next_output(request("Outputs"), focused(workspaces)["output"])
        action("FocusMonitor", output=target)
    elif argv == ["stash"]:
        stash(workspaces)
    elif argv == ["unstash"]:
        unstash(workspaces)
    elif len(argv) == 2 and argv[0] == "swap" and argv[1].isdigit() and int(argv[1]) > 0:
        here = focused(workspaces)
        swap(here, swap_target(workspaces, here["output"], int(argv[1])))
    elif len(argv) == 2 and argv[0] in ("focus", "move") and argv[1].isdigit() and int(argv[1]) > 0:
        target = by_id(nth_workspace(workspaces, focused(workspaces)["output"], int(argv[1])))
        if argv[0] == "focus":
            action("FocusWorkspace", reference=target)
        else:
            action("MoveWindowToWorkspace", window_id=None, reference=target, focus=True)
    else:
        sys.exit(
            "Usage: workspace.py focus N | move N | swap N | scratchpad | next-monitor"
            " | stash | unstash"
        )


if __name__ == "__main__":
    main(sys.argv[1:])

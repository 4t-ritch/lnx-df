#!/usr/bin/env python3
"""Workspace helpers that niri has no native action for.

focus N / move N  act on the Nth workspace, not counting the scratchpad
scratchpad        toggle the scratchpad workspace
stash / unstash   move the focused window into / out of the scratchpad
"""
import sys

from niri_ipc import action, request

SCRATCHPAD = "magic"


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


def scratchpad(workspaces):
    return next((w for w in workspaces if w["name"] == SCRATCHPAD), None)


def drop_if_empty():
    """Forget the scratchpad once empty, so it leaves no blank row in the overview."""
    pad = scratchpad(request("Workspaces"))
    if pad and not any(w["workspace_id"] == pad["id"] for w in request("Windows")):
        action("UnsetWorkspaceName", reference=by_id(pad))


def stash(workspaces):
    window = request("FocusedWindow")
    if not window or focused(workspaces)["name"] == SCRATCHPAD:
        return
    pad = scratchpad(workspaces)
    if pad is None:
        # niri always keeps one empty workspace at the end.
        pad = regular_workspaces(workspaces, focused(workspaces)["output"])[-1]
        if pad["id"] == window["workspace_id"]:
            return
        action("SetWorkspaceName", name=SCRATCHPAD, workspace=by_id(pad))
    action("MoveWindowToWorkspace", window_id=window["id"], reference=by_id(pad), focus=True)


def unstash(workspaces):
    window = request("FocusedWindow")
    if not window or focused(workspaces)["name"] != SCRATCHPAD:
        return
    action("FocusWorkspacePrevious")
    target = focused(request("Workspaces"))
    action("MoveWindowToWorkspace", window_id=window["id"], reference=by_id(target), focus=True)
    drop_if_empty()


def toggle(workspaces):
    pad = scratchpad(workspaces)
    if pad is None:
        return
    if pad["is_focused"]:
        action("FocusWorkspacePrevious")
        drop_if_empty()
    else:
        action("FocusWorkspace", reference=by_id(pad))


def main(argv):
    workspaces = request("Workspaces")
    if argv == ["scratchpad"]:
        toggle(workspaces)
    elif argv == ["stash"]:
        stash(workspaces)
    elif argv == ["unstash"]:
        unstash(workspaces)
    elif len(argv) == 2 and argv[0] in ("focus", "move") and argv[1].isdigit() and int(argv[1]) > 0:
        target = by_id(nth_workspace(workspaces, focused(workspaces)["output"], int(argv[1])))
        if argv[0] == "focus":
            action("FocusWorkspace", reference=target)
        else:
            action("MoveWindowToWorkspace", window_id=None, reference=target, focus=True)
    else:
        sys.exit("Usage: workspace.py focus N | move N | scratchpad | stash | unstash")


if __name__ == "__main__":
    main(sys.argv[1:])

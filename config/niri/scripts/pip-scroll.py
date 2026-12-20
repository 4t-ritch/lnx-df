#!/usr/bin/env python3
"""Resize the focused picture-in-picture window, or switch workspace otherwise.

Usage: pip-scroll.py up|down

Scrolling down stops before the empty workspace that niri always keeps at the end, except
among the first five, which are meant to exist even when empty.
"""
import re
import sys

from niri_ipc import action, request
from workspace import by_id, focused, workspace_below

STEP = 48
MIN_WIDTH = 240
MARGIN = 8
PIP_TITLE = re.compile(r"^[Pp]icture[ -]in[ -][Pp]icture$")


def is_pip(window):
    return bool(
        window
        and window["app_id"] == "brave-browser"
        and window["is_floating"]
        and PIP_TITLE.match(window["title"] or "")
    )


def resized(size, step, area):
    """Return the new size, keeping the aspect ratio and fitting the screen area."""
    ratio = size[0] / size[1]
    maximum = int(min(area[0] - 2 * MARGIN, (area[1] - 2 * MARGIN) * ratio))
    width = max(min(MIN_WIDTH, maximum), min(maximum, size[0] + step))
    return width, round(width / ratio)


def main(argv):
    if argv not in (["up"], ["down"]):
        sys.exit("Usage: pip-scroll.py up|down")
    up = argv == ["up"]
    window = request("FocusedWindow")
    if not is_pip(window):
        if up:
            action("FocusWorkspaceUp")
            return
        workspaces = request("Workspaces")
        target = workspace_below(workspaces, focused(workspaces))
        if target:
            # By id, so that overlapping scroll steps cannot overshoot.
            action("FocusWorkspace", reference=by_id(target))
        return

    output = request("FocusedOutput")["logical"]
    size = window["layout"]["window_size"]
    width, height = resized(size, STEP if up else -STEP, (output["width"], output["height"]))
    if [width, height] == list(size):
        return
    action("SetWindowWidth", id=window["id"], change={"SetFixed": width})
    action("SetWindowHeight", id=window["id"], change={"SetFixed": height})
    # Keep the lower-right corner in place.
    action(
        "MoveFloatingWindow", id=window["id"],
        x={"AdjustFixed": size[0] - width}, y={"AdjustFixed": size[1] - height},
    )


if __name__ == "__main__":
    main(sys.argv[1:])

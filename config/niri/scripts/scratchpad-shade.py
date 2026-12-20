#!/usr/bin/env python3
"""Dim everything behind the scratchpad and keep it isolated while it is open.

The shade is a window that waits on the hidden output with the scratchpad windows. While it
is shown, new windows join the scratchpad, and leaving the workspace closes it.
"""
import json
import os
import socket
import sys
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

import workspace as pad  # noqa: E402
from niri_ipc import action, request  # noqa: E402
from scratchpad_state import load_members, locked, save_members  # noqa: E402

# Windows that are never adopted: they cover the screen for a moment.
TRANSIENT = {"flameshot", pad.SHADE}


def shown_workspace(windows, workspaces, members):
    """Return the workspace the scratchpad is open on, or None while it is hidden."""
    used = {
        w["workspace_id"] for w in windows if w["id"] in members or w["app_id"] == pad.SHADE
    }
    return next(
        (w for w in workspaces if w["id"] in used and w["output"] != pad.HIDDEN_OUTPUT), None
    )


def should_adopt(window, home, members):
    return (
        window["workspace_id"] == home["id"]
        and window["id"] not in members
        and not window["is_floating"]
        and window["app_id"] not in TRANSIENT
    )


@locked
def close():
    workspaces = request("Workspaces")
    home = shown_workspace(request("Windows"), workspaces, load_members())
    if home:
        pad.hide(list(load_members()), workspaces, home["output"])


@locked
def adopt(window_id):
    windows, workspaces = request("Windows"), request("Workspaces")
    home = shown_workspace(windows, workspaces, load_members())
    window = next((w for w in windows if w["id"] == window_id), None)
    if home and window and home["is_focused"] and should_adopt(window, home, load_members()):
        pad.add(window, workspaces)


@locked
def forget(window_id):
    members = load_members()
    if window_id not in members:
        return
    del members[window_id]
    save_members(members)
    workspaces = request("Workspaces")
    home = shown_workspace(request("Windows"), workspaces, members)
    if home and members:
        pad.show(list(members), home)
    elif home:
        pad.hide([], workspaces, home["output"])


@locked
def follow_maximized(window_id):
    """Put the rest away while a window is maximized, and bring it back afterwards.

    niri takes maximized and fullscreen windows out of the floating layer, so the shade
    would cover them.
    """
    members = load_members()
    if window_id not in members:
        return
    windows, workspaces = request("Windows"), request("Workspaces")
    window = next((w for w in windows if w["id"] == window_id), None)
    home = shown_workspace(windows, workspaces, members)
    if not window or not home or window["workspace_id"] != home["id"]:
        return
    shade = pad.find_shade(windows)
    shaded = shade and shade["workspace_id"] == home["id"]
    if not window["is_floating"] and shaded:
        pad.hide([i for i in members if i != window_id], workspaces, home["output"])
        action("FocusWindow", id=window_id)
    elif window["is_floating"] and not shaded:
        pad.show([i for i in members if i != window_id] + [window_id], home)


@locked
def left(workspace_id):
    # Nobody can see the hidden output, so it must never keep the keyboard.
    workspaces = pad.leave_hidden_output(request("Workspaces"))
    home = shown_workspace(request("Windows"), workspaces, load_members())
    active = next((w for w in workspaces if w["id"] == workspace_id), None)
    if home and active and active["output"] == home["output"] and active["id"] != home["id"]:
        pad.hide(list(load_members()), workspaces, home["output"])


def watch():
    known = {w["id"] for w in request("Windows")}
    with socket.socket(socket.AF_UNIX) as conn:
        conn.connect(os.environ["NIRI_SOCKET"])
        conn.sendall(b'"EventStream"\n')
        for line in conn.makefile("rb"):
            event = json.loads(line)
            try:
                if "WindowOpenedOrChanged" in event:
                    window_id = event["WindowOpenedOrChanged"]["window"]["id"]
                    if window_id not in known:
                        known.add(window_id)
                        adopt(window_id)
                    else:
                        follow_maximized(window_id)
                elif "WindowClosed" in event:
                    known.discard(event["WindowClosed"]["id"])
                    forget(event["WindowClosed"]["id"])
                elif "WorkspaceActivated" in event:
                    left(event["WorkspaceActivated"]["id"])
            except (OSError, RuntimeError, StopIteration) as error:
                print(f"scratchpad-shade: {error}", file=sys.stderr)
    GLib.idle_add(Gtk.main_quit)


def wait_for_hidden_output():
    for _ in range(50):
        if pad.HIDDEN_OUTPUT in request("Outputs"):
            return True
        time.sleep(0.2)
    return False


def on_close(*_args):
    threading.Thread(target=close, daemon=True).start()
    return True


def main():
    if not wait_for_hidden_output():
        sys.exit("scratchpad-shade: no hidden output, the scratchpad opens without a shade")
    GLib.set_prgname(pad.SHADE)
    window = Gtk.Window(title="Scratchpad")
    window.set_decorated(False)
    window.set_app_paintable(True)
    window.set_visual(window.get_screen().get_rgba_visual())
    window.set_default_size(640, 480)
    css = Gtk.CssProvider()
    css.load_from_data(b"window { background: rgba(16, 16, 17, 0.55); }")
    window.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    window.connect("button-press-event", on_close)
    window.connect("delete-event", on_close)
    window.show_all()
    threading.Thread(target=watch, daemon=True).start()
    Gtk.main()


if __name__ == "__main__":
    main()

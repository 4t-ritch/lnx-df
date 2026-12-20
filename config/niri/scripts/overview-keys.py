#!/usr/bin/env python3
"""Move around the overview with H, J, K and L.

niri has no bindings that apply only in the overview, and a plain H binding would take the
letter away from every app. So an invisible surface takes the keyboard while the overview is
open. niri then stops seeing its own overview keys, which are handled here as well.
"""
import json
import os
import socket
import sys
import threading

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

from niri_ipc import action  # noqa: E402

NAMESPACE = "niri-overview-keys"
LEFT, RIGHT = "FocusColumnLeft", "FocusColumnRight"
UP, DOWN = "FocusWindowOrWorkspaceUp", "FocusWindowOrWorkspaceDown"
ACTIONS = {
    "h": LEFT, "j": DOWN, "k": UP, "l": RIGHT,
    "left": LEFT, "down": DOWN, "up": UP, "right": RIGHT,
    "escape": "CloseOverview", "return": "CloseOverview",
}
MODIFIERS = (
    Gdk.ModifierType.SHIFT_MASK
    | Gdk.ModifierType.CONTROL_MASK
    | Gdk.ModifierType.MOD1_MASK
    | Gdk.ModifierType.SUPER_MASK
)


def action_for(key, modified):
    """Return the niri action for a key name, or None to ignore the key."""
    return None if modified else ACTIONS.get(key.lower())


def on_key(_window, event):
    kind = action_for(Gdk.keyval_name(event.keyval) or "", bool(event.state & MODIFIERS))
    if kind:
        try:
            action(kind)
        except (OSError, RuntimeError) as error:
            print(f"overview-keys: {error}", file=sys.stderr)
    return True


def grab(monitor):
    """Take the keyboard on one monitor with a transparent one-pixel surface."""
    window = Gtk.Window()
    window.set_app_paintable(True)
    window.set_visual(window.get_screen().get_rgba_visual())
    window.set_size_request(1, 1)
    GtkLayerShell.init_for_window(window)
    GtkLayerShell.set_namespace(window, NAMESPACE)
    GtkLayerShell.set_monitor(window, monitor)
    GtkLayerShell.set_layer(window, GtkLayerShell.Layer.TOP)
    GtkLayerShell.set_anchor(window, GtkLayerShell.Edge.TOP, True)
    GtkLayerShell.set_anchor(window, GtkLayerShell.Edge.LEFT, True)
    GtkLayerShell.set_exclusive_zone(window, -1)
    GtkLayerShell.set_keyboard_mode(window, GtkLayerShell.KeyboardMode.EXCLUSIVE)
    window.connect("key-press-event", on_key)
    window.show_all()
    return window


def update(grabs, is_open):
    while grabs:
        grabs.pop().destroy()
    if is_open:
        # niri gives the keyboard to the focused monitor's surface, so each one needs its own.
        display = Gdk.Display.get_default()
        grabs.extend(grab(display.get_monitor(i)) for i in range(display.get_n_monitors()))


def watch(grabs):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.connect(os.environ["NIRI_SOCKET"])
        conn.sendall(b'"EventStream"\n')
        for line in conn.makefile("rb"):
            event = json.loads(line).get("OverviewOpenedOrClosed")
            if event:
                GLib.idle_add(update, grabs, event["is_open"])
    GLib.idle_add(Gtk.main_quit)


def main():
    if not GtkLayerShell.is_supported():
        sys.exit("overview-keys: the compositor has no layer shell")
    threading.Thread(target=watch, args=([],), daemon=True).start()
    Gtk.main()


if __name__ == "__main__":
    main()

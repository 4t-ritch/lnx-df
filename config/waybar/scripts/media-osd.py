#!/usr/bin/env python3
"""Animated on-screen notice for media.sh, styled like the swayosd volume one.

Started by media.sh on first use with the first event as arguments, "ACTION PLAYER", and
then kept running to read one event per line from a FIFO.
"""
import fcntl
import os
import sys

import cairo
import gi

os.environ["GDK_BACKEND"] = "wayland"
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gio, GLib, Gtk, GtkLayerShell, Pango  # noqa: E402

ICONS = {
    "next": "media-skip-forward-symbolic",
    "prev": "media-skip-backward-symbolic",
    "play": "media-playback-start-symbolic",
    "pause": "media-playback-pause-symbolic",
}
SLIDES = {
    "next": Gtk.StackTransitionType.SLIDE_LEFT,
    "prev": Gtk.StackTransitionType.SLIDE_RIGHT,
}
VISIBLE_MS = 1800
POLL_MS = 120
SLIDE_MS = 220
FADE_MS = 140
TEXT_WIDTH = 200  # At least; longer titles widen the card up to TITLE_CHARS.
TITLE_CHARS = 34
CSS = b"""
window { background: transparent; }
#card {
  padding: 14px 20px;
  border: 1px solid rgba(201, 201, 203, 0.70);
  background: rgba(26, 27, 28, 0.98);
}
#card image { color: #dedee0; }
#title { font: 500 13px "Noto Sans"; color: #dedee0; }
#artist { font: 12px "Noto Sans"; color: #97979a; }
#progress trough, #progress progress { min-height: 3px; border: none; border-radius: 0; }
#progress trough { background: #343435; }
#progress progress { background: #c9c9cb; }
"""


def parse_track(output, player):
    """Return (title, artist), or None while the player reports no title."""
    title, _, artist = output.strip("\n").partition("\t")
    if not title.strip():
        return None
    return title.strip(), artist.strip() or friendly_name(player)


def parse_progress(position, length):
    """Return the played fraction, or None for players without a known length."""
    try:
        return min(1.0, max(0.0, int(position) / int(length)))
    except (ValueError, ZeroDivisionError):
        return None


def friendly_name(player):
    return player.split(".")[0].capitalize()


class Osd:
    def __init__(self):
        self.player = None
        self.action = "next"
        self.track = None
        self.tracks = {}
        self.hide_timer = self.poll_timer = self.fade = 0
        self.opacity = 0.0

        self.window = Gtk.Window()
        self.window.set_app_paintable(True)
        self.window.set_visual(self.window.get_screen().get_rgba_visual())
        GtkLayerShell.init_for_window(self.window)
        GtkLayerShell.set_namespace(self.window, "media-osd")
        GtkLayerShell.set_layer(self.window, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self.window, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_margin(self.window, GtkLayerShell.Edge.BOTTOM, 168)
        GtkLayerShell.set_exclusive_zone(self.window, -1)
        # Wider than any card, so that only the card changes size.
        self.window.set_size_request(440, 70)

        self.icons = self.new_stack()
        self.texts = self.new_stack()
        self.progress = Gtk.ProgressBar(name="progress", margin_top=9, no_show_all=True)
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        column.set_size_request(TEXT_WIDTH, -1)
        column.add(self.texts)
        column.add(self.progress)
        self.card = Gtk.Box(spacing=18, halign=Gtk.Align.CENTER, name="card")
        self.card.add(self.icons)
        self.card.add(column)
        self.window.add(self.card)

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            self.window.get_screen(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    @staticmethod
    def new_stack():
        return Gtk.Stack(
            transition_duration=SLIDE_MS, hhomogeneous=False, interpolate_size=True,
            valign=Gtk.Align.CENTER,
        )

    def slide_in(self, stack, child):
        child.show_all()
        old = stack.get_children()
        stack.add(child)
        slide = SLIDES.get(self.action, Gtk.StackTransitionType.CROSSFADE)
        stack.set_transition_type(slide if self.opacity else Gtk.StackTransitionType.NONE)
        stack.set_visible_child(child)
        GLib.timeout_add(SLIDE_MS * 2, lambda: [w.destroy() for w in old] and False)

    def show_track(self, track):
        if track == self.track and self.texts.get_children():
            return
        self.track = track
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for name, value in zip(("title", "artist"), track):
            text.add(Gtk.Label(
                label=value, name=name, xalign=0, max_width_chars=TITLE_CHARS,
                ellipsize=Pango.EllipsizeMode.END,
            ))
        self.slide_in(self.texts, text)

    def handle(self, action, player):
        if action not in ICONS:
            return
        self.action, self.player = action, player
        self.slide_in(self.icons, Gtk.Image(icon_name=ICONS[action], pixel_size=28))
        if player in self.tracks:
            self.show_track(self.tracks[player])
        elif not self.poll_timer:
            self.show_track((friendly_name(player), ""))
        self.poll()
        if not self.poll_timer:
            self.poll_timer = GLib.timeout_add(POLL_MS, self.poll)
        self.fade_to(1.0)
        if self.hide_timer:
            GLib.source_remove(self.hide_timer)
        self.hide_timer = GLib.timeout_add(VISIBLE_MS, self.hide)

    def poll(self):
        """Follow the track while visible: players take a moment to announce a new one."""
        player = self.player
        process = Gio.Subprocess.new(
            ["playerctl", "-p", player, "metadata", "-f", "{{position}}\t{{mpris:length}}\t{{title}}\t{{artist}}"],
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE,
        )

        def done(process, result):
            try:
                _, output, _ = process.communicate_utf8_finish(result)
            except GLib.Error:
                return
            position, _, rest = (output or "").partition("\t")
            length, _, rest = rest.partition("\t")
            track = parse_track(rest, player)
            if track:
                self.tracks[player] = track
                if player == self.player:
                    self.show_track(track)
                    played = parse_progress(position, length)
                    self.progress.set_visible(played is not None)
                    self.progress.set_fraction(played or 0.0)

        process.communicate_utf8_async(None, None, done)
        return True

    def hide(self):
        self.hide_timer = 0
        GLib.source_remove(self.poll_timer)
        self.poll_timer = 0
        self.fade_to(0.0)
        return False

    def fade_to(self, target):
        if self.fade:
            GLib.source_remove(self.fade)
        if target and not self.window.get_visible():
            self.card.set_opacity(0.0)
            self.window.show_all()
            # Let clicks through.
            self.window.input_shape_combine_region(cairo.Region())
        step = (16 / FADE_MS) * (1 if target else -1)

        def tick():
            self.opacity = min(1.0, max(0.0, self.opacity + step))
            self.card.set_opacity(self.opacity)
            if self.opacity != target:
                return True
            self.fade = 0
            if not target:
                self.window.hide()
            return False

        self.fade = GLib.timeout_add(16, tick)


def main():
    path = sys.argv[1]
    if not os.path.exists(path):
        os.mkfifo(path, 0o600)
    fifo = os.open(path, os.O_RDWR | os.O_NONBLOCK)
    lock = open(path + ".lock", "w")
    if len(sys.argv) == 4:
        os.write(fifo, f"{sys.argv[2]} {sys.argv[3]}\n".encode())
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return  # Another instance took the event.
    osd = Osd()

    def read(*_args):
        for line in os.read(fifo, 4096).decode().splitlines():
            action, _, player = line.partition(" ")
            if player:
                osd.handle(action, player)
        return True

    GLib.io_add_watch(fifo, GLib.PRIORITY_DEFAULT, GLib.IO_IN, read)
    Gtk.main()


if __name__ == "__main__":
    main()

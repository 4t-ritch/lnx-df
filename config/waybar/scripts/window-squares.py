#!/usr/bin/env python3
"""Show one clickable square per window on the active workspace.

Waybar custom modules cannot tell which part of their text was clicked, so each
square is its own module. `--daemon` feeds one FIFO per slot, `--slot N` streams
that slot to Waybar, and `--focus N` focuses the window behind it.
"""
import json
import os
import select
import socket
import sys

SLOTS = 12  # Keep in sync with the custom/window#N modules in config.jsonc.
SQUARE = "■"
REFRESH_SECONDS = 2  # Column swaps emit no event, so reorder on a slow timer.
EVENTS = (
    b"workspace", b"focusedmon", b"activewindow", b"openwindow",
    b"closewindow", b"movewindow", b"changefloatingmode", b"configreloaded",
)


def visible_windows(clients, workspace_id, active_address):
    """Return the workspace's window addresses in column order, limited to the slots."""
    windows = [
        c for c in clients
        if c.get("mapped", True) and c["workspace"]["id"] == workspace_id
    ]
    windows.sort(key=lambda c: (c["at"][0], c["at"][1], c["address"]))
    addresses = [c["address"] for c in windows]
    start = 0
    if active_address in addresses:
        start = max(0, addresses.index(active_address) - SLOTS + 1)
    return addresses[start:start + SLOTS]


def render(addresses, active_address):
    """Return one Waybar JSON line per slot; unused slots are empty and hidden."""
    lines = []
    for slot in range(SLOTS):
        used = slot < len(addresses)
        active = used and addresses[slot] == active_address
        lines.append(json.dumps({
            "text": SQUARE if used else "",
            "class": "active" if active else "inactive",
        }, ensure_ascii=False))
    return lines


def socket_dir():
    return os.path.join(
        os.environ["XDG_RUNTIME_DIR"], "hypr", os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
    )


def request(command):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(2)
        conn.connect(os.path.join(socket_dir(), ".socket.sock"))
        conn.sendall(command.encode())
        data = b""
        while chunk := conn.recv(65536):
            data += chunk
    return data


def query(command):
    return json.loads(request(f"j/{command}"))


def slot_fifo(slot):
    # One directory per compositor, so a nested session never shares FIFOs with its host.
    directory = os.path.join(
        os.environ["XDG_RUNTIME_DIR"], f"lnx-window-squares-{os.environ['WAYLAND_DISPLAY']}"
    )
    os.makedirs(directory, mode=0o700, exist_ok=True)
    path = os.path.join(directory, str(slot))
    try:
        os.mkfifo(path, 0o600)
    except FileExistsError:
        pass
    return path


def niri_request(payload):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(2)
        conn.connect(os.environ["NIRI_SOCKET"])
        conn.sendall(json.dumps(payload).encode() + b"\n")
        with conn.makefile("rb") as stream:
            reply = json.loads(stream.readline())
    return next(iter(reply["Ok"].values())) if isinstance(reply.get("Ok"), dict) else None


def niri_clients(windows):
    """Describe niri windows with the Hyprland fields used here; floating ones go last."""
    return [
        {
            "address": w["id"],
            "workspace": {"id": w["workspace_id"]},
            "at": w["layout"]["pos_in_scrolling_layout"] or [float("inf"), 0],
        }
        for w in windows
    ]


def niri_scratchpad():
    """Return the ids kept by config/niri/scripts/workspace.py, which get no square."""
    try:
        with open(os.environ["NIRI_SOCKET"] + ".scratchpad") as stream:
            return {int(key) for key in json.load(stream)}
    except (FileNotFoundError, ValueError):
        return set()


def on_niri():
    return bool(os.environ.get("NIRI_SOCKET"))


def snapshot():
    if on_niri():
        workspace = next(w for w in niri_request("Workspaces") if w["is_focused"])
        active = workspace["active_window_id"]
        hidden = niri_scratchpad()
        windows = niri_clients(w for w in niri_request("Windows") if w["id"] not in hidden and w["app_id"] != "niri-scratchpad-shade")
        return visible_windows(windows, workspace["id"], active), active
    active = query("activewindow").get("address")
    workspace = query("activeworkspace").get("id")
    return visible_windows(query("clients"), workspace, active), active


def focus(slot):
    addresses, _ = snapshot()
    if slot > len(addresses):
        return
    if on_niri():
        niri_request({"Action": {"FocusWindow": {"id": addresses[slot - 1]}}})
        return
    cursor = query("cursorpos")
    request(f'dispatch hl.dsp.focus({{window="address:{addresses[slot - 1]}"}})')
    # Focusing warps the cursor; put it back so squares can be clicked in a row.
    request(f'dispatch hl.dsp.cursor.move({{x={cursor["x"]}, y={cursor["y"]}}})')


def connect_events(events):
    if on_niri():
        events.connect(os.environ["NIRI_SOCKET"])
        events.sendall(b'"EventStream"\n')
    else:
        events.connect(os.path.join(socket_dir(), ".socket2.sock"))


def is_relevant(data):
    if on_niri():
        return b'{"Window' in data or b'{"Workspace' in data
    return any(line.startswith(EVENTS) for line in data.split(b"\n"))


def daemon():
    # Read-write keeps each FIFO open while Waybar restarts its readers.
    fifos = [os.open(slot_fifo(n), os.O_RDWR | os.O_NONBLOCK) for n in range(1, SLOTS + 1)]
    last = [None] * SLOTS
    with socket.socket(socket.AF_UNIX) as events:
        connect_events(events)
        dirty = True
        while True:
            if dirty:
                try:
                    lines = render(*snapshot())
                except (OSError, ValueError, StopIteration):
                    lines = last
                for slot, line in enumerate(lines):
                    if line is None or line == last[slot]:
                        continue
                    try:
                        os.write(fifos[slot], f"{line}\n".encode())
                        last[slot] = line
                    except BlockingIOError:
                        pass  # No reader is draining it; retry on the next refresh.
            ready, _, _ = select.select([events], [], [], REFRESH_SECONDS)
            if ready:
                data = events.recv(65536)
                if not data:
                    return
                dirty = is_relevant(data)
            else:
                dirty = True


def main(argv):
    if argv == ["--daemon"]:
        daemon()
    elif len(argv) == 2 and argv[0] in ("--slot", "--focus") and argv[1].isdigit() \
            and 1 <= int(argv[1]) <= SLOTS:
        slot = int(argv[1])
        if argv[0] == "--focus":
            focus(slot)
        else:
            os.execvp("cat", ["cat", slot_fifo(slot)])
    else:
        sys.exit("Usage: window-squares.py --daemon | --slot N | --focus N")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except KeyboardInterrupt:
        pass

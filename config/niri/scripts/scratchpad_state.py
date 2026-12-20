"""Windows that belong to the scratchpad, as {window id: tiled width, or null if it was floating}."""
import fcntl
import functools
import json
import os


def state_path():
    # niri restarts window ids with each session, so the state is tied to its socket.
    return os.environ["NIRI_SOCKET"] + ".scratchpad"


def load_members():
    try:
        with open(state_path()) as stream:
            return {int(key): value for key, value in json.load(stream).items()}
    except (FileNotFoundError, ValueError):
        return {}


def save_members(members):
    path = state_path()
    with open(path + ".tmp", "w") as stream:
        json.dump(members, stream)
    os.replace(path + ".tmp", path)


def locked(function):
    """Run one scratchpad operation at a time, across the shortcuts and the shade."""
    @functools.wraps(function)
    def wrapper(*args):
        with open(state_path() + ".lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            return function(*args)
    return wrapper

"""Minimal client for the niri IPC socket."""
import json
import os
import socket


def request(payload):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(2)
        conn.connect(os.environ["NIRI_SOCKET"])
        conn.sendall(json.dumps(payload).encode() + b"\n")
        with conn.makefile("rb") as stream:
            reply = json.loads(stream.readline())
    if "Err" in reply:
        raise RuntimeError(reply["Err"])
    value = reply["Ok"]
    return next(iter(value.values())) if isinstance(value, dict) else value


def action(kind, /, **fields):
    request({"Action": {kind: fields}})

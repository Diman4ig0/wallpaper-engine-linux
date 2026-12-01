"""we_ipc.py — MIT reference client for wallpaper-engine-linux JSON-RPC IPC.

© 2026 Diman4ig0, MIT. This client is intentionally independent of the GPL-3.0 daemon:
it only speaks a documented line-delimited JSON protocol over a Unix socket.
Shells/carousels may vendor this single file under MIT and implement their own UI.
"""
from __future__ import annotations

import json
import os
import socket
from pathlib import Path


class WEError(RuntimeError):
    pass


class WEClient:
    def __init__(self, socket_path: str | None = None):
        self.path = socket_path or str(
            Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp/opencode")) / "we-linux.sock")

    def call(self, method: str, **params):
        req = json.dumps({"method": method, "params": params}, ensure_ascii=False) + "\n"
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(10)
            s.connect(self.path)
            s.sendall(req.encode("utf-8"))
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
        try:
            resp = json.loads(buf.decode("utf-8", "replace"))
        except json.JSONDecodeError as exc:
            raise WEError(f"invalid response: {buf!r}") from exc
        if not resp.get("ok"):
            raise WEError(str(resp.get("error") or resp))
        return resp

    # convenience API for carousel/browser UIs
    def ping(self): return self.call("ping")
    def status(self): return self.call("status")
    def rescan(self): return self.call("rescan")
    def list(self): return self.call("list")["scenes"]
    def apply(self, scene_id: str, properties=None): return self.call("apply", id=scene_id, properties=properties or {})
    def stop(self): return self.call("stop")
    def set_property(self, scene_id: str, name: str, value): return self.call("set_property", id=scene_id, name=name, value=value)
    def list_properties(self, scene_id: str): return self.call("list_properties", id=scene_id)["properties"]
    def browse(self): return self.call("browse")

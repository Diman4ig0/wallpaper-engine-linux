#!/usr/bin/env python3
"""
we_daemon.py — GPL-3.0 Wallpaper Engine renderer daemon for Linux.

Based on the architecture of linux-wallpaperengine (Almamu/linux-wallpaperengine, GPL-3.0-only).
This file is NEW code, GPL-3.0-only, to stay compatible with the forked engine.

BYOI (bring your own installed copy):
  Requires a purchased & downloaded Wallpaper Engine (Steam appid 431960) installed on this machine.
  We only READ project.json / scene.pkg / preview images / assets from that installation.
  We do NOT patch binaries, do NOT bypass DRM, do NOT read Steam auth/secrets/.acf manifests,
  do NOT inject into processes, and do NOT bundle any proprietary file in this repo.

Purpose: expose a small JSON-RPC API over a Unix socket so shells/carousels can:
  list/apply/stop scenes, set properties, list properties, and open a configurable browser.
The renderer itself is the existing `/usr/bin/linux-wallpaperengine` binary (GPL-3.0).
Clients (e.g. a DMS carousel plugin) may be MIT: they only speak this IPC protocol.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
from pathlib import Path

APPID = "431960"
DEFAULT_BROWSER = "xdg-open https://steamcommunity.com/app/431960/workshop/"

STEAM_ROOTS = [
    os.path.expanduser("~/.local/share/Steam"),
    os.path.expanduser("~/.steam/steam"),
    os.path.expanduser("~/.steam/root"),
    os.path.expanduser("~/.var/app/com.valvesoftware.Steam/.local/share/Steam"),
    os.path.expanduser("~/snap/steam/common/.local/share/Steam"),
    "/mnt/data/SteamLibrary",
]


def log(msg: str) -> None:
    print(f"[we-daemon] {msg}", file=sys.stderr, flush=True)


def scan_dir(root: Path, out: list[Path]) -> None:
    if not root.exists():
        return
    if (root / "project.json").is_file():
        out.append(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in
                       ("bin", "appcache", "config", "userdata", "logs", "dumps")]
        p = Path(dirpath)
        if (p / "project.json").is_file():
            out.append(p)


def we_roots(explicit: str | None) -> list[Path]:
    roots: list[Path] = []
    if explicit:
        p = Path(os.path.expanduser(explicit))
        if p.is_dir():
            roots.append(p)
    for s in STEAM_ROOTS:
        p = Path(s) / "steamapps" / "common" / "wallpaper_engine"
        if p.is_dir():
            roots.append(p)
    # de-dup, preserve order
    seen: set[str] = set()
    uniq: list[Path] = []
    for p in roots:
        k = str(p.resolve())
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


def scan_roots(we: list[Path], backgrounds: Path | None, extra: list[str]) -> list[Path]:
    roots: list[Path] = []
    if backgrounds and backgrounds.is_dir():
        roots.append(backgrounds)
    for w in we:
        projects = w / "projects"
        for sub in ("defaultprojects", "myprojects", "templates"):
            roots.append(projects / sub)
    for s in STEAM_ROOTS + list(extra):
        base = Path(s) / "steamapps" / "workshop"
        roots.append(base / "content" / APPID)
        roots.append(base / "downloads" / APPID)
    for e in extra:
        roots.append(Path(os.path.expanduser(e)))
    seen: set[str] = set()
    out: list[Path] = []
    for r in roots:
        k = str(r)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def read_project(folder: Path) -> dict | None:
    try:
        data = json.loads((folder / "project.json").read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return None
    preview = str(data.get("preview") or "")
    preview_abs = ""
    if preview:
        cand = folder / preview.lstrip("./")
        if cand.is_file():
            preview_abs = str(cand)
    wid = folder.name if folder.name.isdigit() else str(data.get("workshopid") or folder.name)
    return {
        "id": wid,
        "title": str(data.get("title") or folder.name),
        "type": str(data.get("type") or "unknown"),
        "preview_abs": preview_abs,
        "path": str(folder),
        "file": str(data.get("file") or ""),
        "has_scene_pkg": (folder / "scene.pkg").is_file(),
        "properties": parse_props(data),
        "raw": data,
    }


def parse_props(data: dict) -> list[dict]:
    props = ((data.get("general") or {}).get("properties") or {})
    out: list[dict] = []
    for name, p in props.items():
        if not isinstance(p, dict):
            continue
        t = str(p.get("type") or "text").lower()
        out.append({
            "name": name,
            "type": "bool" if t == "checkbox" else t,
            "text": str(p.get("text") or name),
            "value": p.get("value"),
            "min": p.get("min"),
            "max": p.get("max"),
            "step": p.get("step"),
            "options": p.get("options") or p.get("values") or [],
            "order": p.get("order", 0),
        })
    out.sort(key=lambda x: x["order"])
    return out


class Daemon:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.we = we_roots(args.we_root)
        self.backgrounds = Path(os.path.expanduser(args.backgrounds)).resolve() if args.backgrounds else None
        self.assets = Path(os.path.expanduser(args.assets)).resolve() if args.assets else None
        self.scenes: list[Path] = []
        self.engine: subprocess.Popen | None = None
        self.active = ""
        self.props_file = Path(os.path.expanduser("~/.config/we-linux/scene_settings.json"))
        self.scene_settings: dict = self._load_props()
        self.settings_file = Path(os.path.expanduser(args.config)).resolve() if args.config else None
        self.extra_config: dict = self._load_config()
        self.browser_command = args.browser_command or self.extra_config.get(
            "browser_command", DEFAULT_BROWSER)
        self.extra_roots = self.extra_config.get("extra_roots", [])
        self.rescan()

    def _load_props(self) -> dict:
        try:
            return json.loads(self.props_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_props(self) -> None:
        self.props_file.parent.mkdir(parents=True, exist_ok=True)
        self.props_file.write_text(json.dumps(self.scene_settings, indent=2), encoding="utf-8")

    def _load_config(self) -> dict:
        if not self.settings_file or not self.settings_file.is_file():
            return {}
        try:
            return json.loads(self.settings_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def rescan(self) -> None:
        found: list[Path] = []
        for root in scan_roots(self.we, self.backgrounds, self.extra_roots):
            scan_dir(root, found)
        seen: set[str] = set()
        self.scenes = []
        for p in found:
            k = str(p.resolve())
            if k not in seen:
                seen.add(k)
                self.scenes.append(p)
        log(f"scanned {len(self.scenes)} Wallpaper Engine scenes (appid {APPID}, read-only)")

    def scene_list(self) -> list[dict]:
        out = []
        for p in self.scenes:
            w = read_project(p)
            if w:
                w.pop("raw", None)
                out.append(w)
        return out

    def find(self, scene_id: str) -> Path | None:
        for p in self.scenes:
            if p.name == scene_id:
                return p
        for p in self.scenes:
            w = read_project(p)
            if w and w["id"] == scene_id:
                return p
        return None

    def resolve_bg(self, scene_id: str) -> str:
        if "/" in scene_id:
            return scene_id
        p = self.find(scene_id)
        if p:
            return str(p)
        if self.backgrounds:
            cand = self.backgrounds / scene_id
            if cand.is_dir():
                return str(cand)
        return scene_id  # let linux-wallpaperengine resolve `content/431960/<id>` read-only

    def build_args(self, bg: str, props: dict) -> list[str]:
        args = ["linux-wallpaperengine"]
        if self.assets:
            args += ["--assets-dir", str(self.assets)]
        if self.args.mode == "span":
            args += ["--screen-span", self.args.screen]
        else:
            args += ["--screen-root", self.args.screen]
        args += ["--bg", bg]
        args += ["--silent"] if self.args.silent else ["--volume", str(self.args.volume)]
        if self.args.scaling != "default":
            args += ["--scaling", self.args.scaling]
        args += ["--layer", self.args.layer, "--fps", str(self.args.fps)]
        if self.args.hwdec:
            args += ["--hwdec"]
        for name, value in props.items():
            args += ["--set-property", f"{name}={_prop_str(value)}"]
        return args

    def stop(self) -> str:
        if self.engine and self.engine.poll() is None:
            self.engine.terminate()
            try:
                self.engine.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.engine.kill()
        self.engine = None
        self.active = ""
        return "stopped"

    def apply(self, scene_id: str, props: dict | None = None) -> dict:
        if not scene_id:
            return {"ok": False, "error": "scene id required"}
        scene = self.find(scene_id)
        if scene:
            w = read_project(scene) or {}
            base = {p["name"]: p["value"] for p in w.get("properties", [])}
        else:
            base = {}
        base.update(self.scene_settings.get(scene_id, {}).get("properties", {}))
        if props:
            base.update(props)
        bg = self.resolve_bg(scene_id)
        args = self.build_args(bg, base)
        env = dict(os.environ, XDG_SESSION_TYPE="wayland")
        self.stop()
        log("spawn: " + " ".join(shlex.quote(a) for a in args))
        self.engine = subprocess.Popen(args, env=env)
        self.active = scene_id
        return {"ok": True, "scene": scene_id, "bg": bg, "pid": self.engine.pid, "args": args}

    def set_property(self, scene_id: str, name: str, value) -> dict:
        cur = self.scene_settings.setdefault(scene_id, {"properties": {}})
        cur.setdefault("properties", {})[name] = value
        self._save_props()
        if self.active == scene_id:
            return self.apply(scene_id)
        return {"ok": True, "scene": scene_id, "property": name, "value": value}

    def list_properties(self, scene_id: str) -> dict:
        p = self.find(scene_id)
        if not p:
            return {"ok": False, "error": "scene not found"}
        w = read_project(p) or {}
        return {"ok": True, "scene": scene_id, "properties": w.get("properties", [])}

    def browse(self) -> dict:
        try:
            argv = shlex.split(self.browser_command)
            subprocess.Popen(argv, env=dict(os.environ, XDG_SESSION_TYPE="wayland"))
            return {"ok": True, "command": self.browser_command}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)}

    def dispatch(self, req: dict) -> dict:
        method = str(req.get("method") or "")
        p = req.get("params") or {}
        if method == "ping":
            return {"ok": True, "pong": True}
        if method == "status":
            return {
                "ok": True,
                "active": self.active,
                "pid": self.engine.pid if self.engine else None,
                "running": bool(self.engine and self.engine.poll() is None),
                "scenes": len(self.scenes),
                "we_roots": [str(r) for r in self.we],
                "browser_command": self.browser_command,
            }
        if method == "rescan":
            self.rescan()
            return {"ok": True, "scenes": len(self.scenes)}
        if method == "list":
            return {"ok": True, "scenes": self.scene_list()}
        if method == "apply":
            return self.apply(str(p.get("id") or ""), p.get("properties"))
        if method == "stop":
            return {"ok": True, "result": self.stop()}
        if method == "set_property":
            return self.set_property(str(p.get("id") or ""), str(p.get("name") or ""), p.get("value"))
        if method == "list_properties":
            return self.list_properties(str(p.get("id") or ""))
        if method == "browse":
            return self.browse()
        return {"ok": False, "error": f"unknown method: {method}"}


def _prop_str(v) -> str:
    if v is True:
        return "1"
    if v is False:
        return "0"
    if v is None:
        return ""
    if isinstance(v, list):
        return " ".join(str(x) for x in v)
    return str(v)


def main() -> int:
    ap = argparse.ArgumentParser(description="Wallpaper Engine renderer daemon (GPL-3.0)")
    runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp/opencode")
    ap.add_argument("--socket", default=str(Path(runtime) / "we-linux.sock"))
    ap.add_argument("--we-root", default="", help="explicit path to installed wallpaper_engine (BYOI)")
    ap.add_argument("--backgrounds", default=os.path.expanduser("~/wallpapers-we"))
    ap.add_argument("--assets", default="")
    ap.add_argument("--screen", default="*", help="wl_output name, e.g. DP-1")
    ap.add_argument("--mode", choices=["root", "span"], default="root")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--scaling", default="default")
    ap.add_argument("--layer", default="background")
    ap.add_argument("--silent", action="store_true", default=True)
    ap.add_argument("--volume", type=int, default=50)
    ap.add_argument("--hwdec", action="store_true")
    ap.add_argument("--browser-command", default=DEFAULT_BROWSER)
    ap.add_argument("--config", default=os.path.expanduser("~/.config/we-linux/daemon.json"))
    args = ap.parse_args()

    import socketserver

    daemon = Daemon(args)

    class Handler(socketserver.StreamRequestHandler):
        def handle(self) -> None:
            try:
                line = self.rfile.readline().decode("utf-8", "replace")
                req = json.loads(line or "{}")
                resp = daemon.dispatch(req)
            except Exception as exc:  # noqa: BLE001
                resp = {"ok": False, "error": str(exc)}
            self.wfile.write((json.dumps(resp, ensure_ascii=False) + "\n").encode("utf-8"))

    class Server(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True
        allow_reuse_address = True

    sock = Path(os.path.expanduser(args.socket))
    sock.parent.mkdir(parents=True, exist_ok=True)
    if sock.exists():
        sock.unlink()  # our own stale socket only
    with Server(str(sock), Handler) as server:
        log(f"listening on {sock}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    daemon.stop()
    if sock.exists():
        sock.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

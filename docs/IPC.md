# IPC protocol (line-delimited JSON over Unix socket)

Default socket: `${XDG_RUNTIME_DIR:-/tmp/opencode}/we-linux.sock`.
Auth: none (local socket, user permissions only). One JSON object per line, one JSON response per line.

## Methods

| method | params | response |
|---|---|---|
| `ping` | – | `{ok:true,pong:true}` |
| `status` | – | `{ok,active,pid,running,scenes,we_roots,browser_command}` |
| `rescan` | – | `{ok,scenes}` |
| `list` | – | `{ok,scenes:[{id,title,type,preview_abs,path,file,has_scene_pkg,properties}]}` |
| `apply` | `id`, optional `properties{}` | `{ok,scene,bg,pid,args}` — spawn `linux-wallpaperengine` |
| `stop` | – | `{ok,result}` |
| `set_property` | `id`,`name`,`value` | `{ok,scene,property,value}` (re-applies if active) |
| `list_properties` | `id` | `{ok,scene,properties:[{name,type,text,value,min,max,step,options,order}]}` |
| `browse` | – | `{ok,command}` — runs `browser_command` (default WE Workshop, configurable to Crosshair X browser) |

Example:
```
{"method":"apply","params":{"id":"1081733658","properties":{"Color":"1 0 0"}}}
```

## License boundary

- `daemon/we_daemon.py` and the forked renderer are **GPL-3.0-only**.
- `clients/python/we_ipc.py` is **MIT**; it only speaks this protocol over a socket. A shell plugin may vendor it without becoming a GPL derivative, provided it does not link/copy GPL code.
- Do not bundle Wallpaper Engine binaries/assets; BYOI read-only only.

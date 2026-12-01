# License status

- Renderer fork: **GPL-3.0-only** (Almamu/linux-wallpaperengine). `LICENSE` is upstream's GPL-3.0. `daemon/we_daemon.py` is new GPL-3.0-only code, compatible with the fork. All GPL notices/history preserved; no relicense.
- IPC reference client `clients/python/we_ipc.py`: **MIT © 2026 Diman4ig0**. Separate process protocol client, not a derivative of GPL internals. Shell/carousel plugins can use it while staying MIT.
- Proprietary Wallpaper Engine: **not in repo**. BYOI: user supplies purchased installed Windows copy; we read `project.json`/`scene.pkg`/assets read-only. No patching, no DRM circumvention, no Steam auth/secrets, no `.acf`/`.vdf` manifests.
- GPL obligations for the engine stay with the engine; nothing here strips or weakens them. If you distribute the daemon, provide source under GPL-3.0-only.

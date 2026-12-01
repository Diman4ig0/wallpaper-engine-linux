# wallpaper-engine-linux

**Wallpaper Engine, переписанный для Linux** — как открытый демон + IPC API.

- **Рендер:** форк `Almamu/linux-wallpaperengine` → **`Diman4ig0/wallpaper-engine-linux`**, **GPL-3.0-only**. Атрибуция и `LICENSE` сохранены. Бинарники/ассеты WE **не bundled**.
- **Архитектура:** **GPL-3.0 daemon** (`daemon/we_daemon.py`) слушает Unix-socket и управляет рендером; **MIT IPC-клиент** (`clients/python/we_ipc.py`) — тонкий протокольный слой, который можно встроить в карусель/шелл без заражения GPL (arm's length IPC).
- **BYOI:** требуется **купленная и скачанная Windows-версия Wallpaper Engine в Steam** (appid **431960**). Мы только читаем `project.json` / `scene.pkg` / превью / `assets` read-only.

## Что можно делать

- `list` — список сцен (`project.json`, типы `scene/video/web`, numeric workshop id).
- `apply` — рендер через `linux-wallpaperengine` (`--screen-root`/`--screen-span`, `--bg`, `--layer background`, `--silent`, `--scaling`, `--fps`, `--hwdec`, `--assets-dir`, `--set-property`, `XDG_SESSION_TYPE=wayland`).
- `set_property` / `list_properties` — `project.json general.properties` (`color/slider/bool/combo/checkbox/text`), `--set-property name=value`, сохранение в `~/.config/we-linux/scene_settings.json` (не в Steam).
- `stop`, `rescan`, `status`.
- `browse` — открыть **настраиваемую команду браузера** (по умолчанию Broadway Workshop appid 431960; можно подменить на реальный браузер Crosshair X / другую команду из конфига). Это让您 делает «кнопку browse в своей интерпретации».

## BYOI / DRM / безопасность

Как у коллеги с Crosshair X (その実装を確認済み):
- ищем установленную копию по известным путям Steam и `~/.../steamapps/common/wallpaper_engine`; при желании путь задаётся `--we-root`. Это **пре陆军condition покупки**, а не техническая проверка владения;
- **не патчим бинарники**, не трогаем Steam, не читаем `.acf`/`.vdf` manifests, Steam auth/tokens/secrets;
- **не обходим DRM**, не инъектимся в процессы, не обходим anti-cheat, не меняем игру;
- исходники proprietary WE и его ассеты **не попадают в репозиторий**.

## Запуск

```bash
python3 daemon/we_daemon.py \
  --socket "${XDG_RUNTIME_DIR:-/tmp/opencode}/we-linux.sock" \
  --we-root /mnt/data/SteamLibrary/steamapps/common/wallpaper_engine \
  --backgrounds ~/wallpapers-we \
  --assets /mnt/data/SteamLibrary/steamapps/common/wallpaper_engine/assets \
  --screen DP-1 --mode root --fps 30 --layer background
```

Клиент:
```python
from we_ipc import WEClient
we = WEClient()
we.status(); we.rescan()
scenes = we.list()
we.apply(scenes[0]["id"], {"SomeProperty": "1"})
we.set_property(scenes[0]["id"], "Color", "1 0 0")
we.browse()   # откроет browser_command из конфига
```

Полный протокол: `docs/IPC.md`. BYOI-детали: `docs/BYOI.md`. Лицензии: `LICENSE`, `NOTICE.md`, `LICENSE-STATUS.md`.

## Honest limits

- «Работать в точности как на Windows» **не гарантировано**: часть proprietary shader/particle/audio-поведения зависит от D3D11/MediaFoundation/WebView2; совместимость определяется возможностями `linux-wallpaperengine`. Это **не копия движка WE**, а открытая реализация по наблюдаемым форматам.
- Не вижу пиксели; FPS не выдумываю; Wayland/wlr-layer-shell поведение проверяется процессом и argv, а не визуально.
- `scene.pkg` разбирается read-only; извлечение — только в новые папки пользователя, без clobber/move/delete source.
- Старый DMS-плагин `wallpaperEngineCarousel` помечен `DEVELOPMENT DROPPED` и заархивирован на GitHub.

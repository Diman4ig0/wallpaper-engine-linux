# BYOI — bring your own installed Wallpaper Engine

Основано на схеме, которую коллега реализовал в `crosshair-x-port` (проверено read-only):

- installed app ищется по путям (`~/.local/share/Steam`, `~/.steam/steam`, `~/.steam/root`, flatpak/snap, `/mnt/data/SteamLibrary`) и по `libraryfolders.vdf` **только для discovery дополнительных library-путей**; `appmanifest*.vdf` не читается;
- покупка — документированное precondition, а не техническая проверка через Steam API;
- patch применяется только к распакованному JS-бандлу (`app/out/main/index.js`), с `patches.json` exact find/replace и backup в `patches/backup/`; бинарники и DLL пропускаются;
- Steam закрывается только для редактирования `shortcuts.vdf` (иначе Steam перезапишет изменение при выходе);
- границы: без DRM/license bypass, без инъекций в процессы, без чтения Steam auth/secrets, без обхода anti-cheat.

## Наш вариант для WE

Мы **не патчим Wallpaper Engine вообще**. Требуем установленную купленную копию как источник данных:

```
<steam>/steamapps/common/wallpaper_engine/
  project.json        (в projects/ и workshop/content/431960/*)
  scene.pkg           (PKGV, read-only)
  assets/             (шейдеры/материалы/particles)
  preview.jpg/gif
```

Демон:
- принимает `--we-root` (явный путь) или ищет по known roots;
- сканирует только `project.json`, не читает Steam manifests/auth/secrets;
- рендерит через открытый `linux-wallpaperengine` (GPL-3.0), а не через Windows PE;
- пишет свои настройки только в `~/.config/we-linux/`, никогда в Steam/WE.

## Если нужна «та же кнопка в библиотеке Steam»

Коллега пока **не** добавил launch original app / browser в свою порту; он создаёт не-Steam ярлык `Crosshair X (Linux)`, переиспользуя appid только для внутренних проверок, и рекомендует скрыть оригинальную Windows-запись, а не удалять. Для нашей системы `browse` — это конфигурируемая команда (`browser_command` в `~/.config/we-linux/daemon.json`). Подставь команду запуска реального браузера/приложения, и карусель вызовет её через `dms ipc call wallpaperEngineCarousel browse` или свой IPC-клиент.

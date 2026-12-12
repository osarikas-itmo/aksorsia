# Установка, конфигурация и проверки

## Каталоги

- `~/aksorsia`: репозиторий и отдельный Python venv; remote только upstream.
- `~/.aksorsia`: config/auth/sessions/skills/logs; mode 0700, auth 0600.
- `~/.config/aksorsia-desktop`: Electron userData, отдельно от FreeHand.
- `~/.local/bin/aksorsia`: launcher в отдельный venv.
- `~/.local/share/applications/aksorsia.desktop`, `.../icons/hicolor/512x512/apps/aksorsia.png`.

Fish/Wayland не требуют правки shell config. Если ~/.local/bin отсутствует в PATH,
запустите `~/aksorsia/.venv/bin/aksorsia`. `aksorsia desktop` не читает desktop userData FreeHand.
`AKSORSIA_HOME` — private state override, FreeHand home использовать нельзя.

## Desktop из исходников

```sh
uv sync --extra dev
(cd desktop && npm ci)
./install-aksorsia.sh
aksorsia desktop
```

При сборке на этой машине npm отсутствовал в PATH; временный npm был получен из официального npm registry,
Electron загружен из официального release, SHA256 сверён с checksums установленного npm-пакета.
Системный Node/FreeHand не менялись. Dev runtime уже размещён внутри desktop/node_modules.

Автономный комплект CLI собирается `sh desktop/scripts/bundle-cli.sh`; desktop упаковка:
`cd desktop && npx electron-builder --linux dir --publish never` (не публикует).
Полная сборка и перенос на другие Linux-машины требуют отдельного тестирования.
На Wayland допускается безвредное предупреждение Chromium о Vulkan; sandbox не отключён.

## Проверки без реальных model API

```sh
uv run pyflakes src tests .github/scripts
uv run pytest -q tests/test_aksorsia_cli.py tests/test_aksorsia_profiles.py tests/test_aksorsia_media.py
FREEHAND_CHROME=$PWD/scripts/test-browser uv run pytest -q tests/test_aksorsia_ui.py --require-browser
uv run --no-project --python 3.9 python -I -c \
  "import sys; sys.path.insert(0, 'src/freehand/runtime'); import agent, providers, auth, media"
AKSORSIA_HOME=/tmp/aksorsia-smoke uv run aksorsia desktop --smoke
```

`scripts/test-browser` — адаптер реального Chromium из Electron для исходных CDP-тестов upstream,
без отключения sandbox и без установки браузера в систему.
Тесты используют отдельный временный home и scripted/fake providers. Нельзя запускать тесты с реальными токенами.

## Удаление

Закройте приложение, дождитесь/остановите задачи. Удалите только Aksorsia launcher/icon/desktop entry.
Репозиторий и `~/.aksorsia` содержат результаты и беседы: удалять их только после backup.
Не удаляйте `freehand`, `~/.freehand`, ZERO FRAME, ~/.agents или ~/.codex.

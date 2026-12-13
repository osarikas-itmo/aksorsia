# Обновления из FreeHand

`upstream` — https://github.com/microsoft/FreeHand.git.
`origin` — https://github.com/osarikas-itmo/aksorsia.git, основная ветка — `main`.
Сохраняются исходная Git-история, MIT и copyright notices. Внутренний пакет `freehand` намеренно не переименован.

```sh
git fetch upstream
git switch -c integration/freehand-YYYYMMDD main
git merge --no-ff upstream/main
# Разрешить конфликты, не запуская установщик upstream и не заменяя Aksorsia.
uv sync --extra dev
uv run pyflakes src tests .github/scripts
uv run pytest -q tests/test_aksorsia_media.py tests/test_aksorsia_profiles.py tests/test_aksorsia_cli.py
FREEHAND_CHROME=$PWD/scripts/test-browser uv run pytest -q tests/test_aksorsia_ui.py --require-browser
uv run --no-sync python .github/scripts/ci.py parallel --shards 3 -- uv run --no-sync pytest -q --suite=core
# Проверить desktop, затем локально merge в main.
```

Aksorsia self-update не запускает `uv tool install freehand-ai` и не скачивает Microsoft release.
UI Check updates — информационное сообщение о локальном Git-процессе.
Не публиковать, не создавать releases/tags и не выполнять push без разрешения Osarikas.

Зоны патчей: `runtime/media.py`, user-parts/native-video hooks в agent/providers,
OAuth registration key/pinned store, media endpoints в server, UI integration в app/index,
собственные `aksorsia.*` и пакет `aksorsia`, отдельная desktop identity.
Core version 0.1.5 не заменяет fork version 0.2.0; исходное upstream-правило равенства всех четырёх
версий больше не относится к версии самостоятельного приложения.

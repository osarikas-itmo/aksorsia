# Aksorsia

**Персональная AI-рабочая станция Osarikas. Код, анимация, звук и проекты в одном локальном приложении.**

Самостоятельный open-source форк [Microsoft FreeHand](https://github.com/microsoft/FreeHand), MIT.
Aksorsia — анаграмма Osarikas. Автор изменений: **Osarikas**. Не связан с Microsoft, OpenAI или Mojang.

## Что работает в 0.2

- CLI **`aksorsia`**, отдельные настройки/аккаунты/сессии **`~/.aksorsia`**.
- Собственное Electron-приложение, иконка и Linux menu entry. Wayland smoke проверен на этой машине.
- Предоставленный Osarikas минималистичный знак «A», спокойная graphite/mineral-green палитра.
- Вращающаяся **текстурированная 3D-голова скина Osarikas**: шесть сторон + прозрачный внешний слой,
  без WebGL-зависимостей; уважает reduced-motion и останавливается в скрытой вкладке.
- **Media lab**: audio/video upload, project-local import, кадры с таймкодами и аудиосигнальный QC.
- Встроенные **audio/video players с перемоткой**; изображения, code, Markdown, PDF и другие previews сохранены.
- **ChatGPT accounts**: официальная OAuth-авторизация, отдельные регистрации, названия,
  ручное переключение через повторную авторизацию и локальная статистика.
  Дополнительно — opt-in автоматический OAuth-handoff с продолжением задачи после подтверждённого входа.
- **Resources**: доступная RAM, RSS сервиса, load average, место, активные agent turns, FFmpeg readiness.
- Skills **media-review** и **zero-frame**: контур «render → inspect → fix», read-only discovery студии.
- Нативные `input_audio` и client-side `video_read`: реализованы и проверены на fake API,
  **только для явно разрешённой Astra API-конфигурации**, не для ChatGPT-подписки.

### Важное ограничение OpenAI

GPT-6.3 Astra действительно поддерживает Audio Understanding и Video Understanding.
Но [официальный Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations)
сейчас **не поддерживает audio/video input, Files upload или transcription API**.
Возможности модели и разрешения токена — разные вещи.

Поэтому с подпиской Aksorsia использует **локальный FFmpeg + image understanding**.
Звуковые измерения не являются распознаванием речи, эмоций или семантическим пониманием звука.
Для речи предусмотрен необязательный CPU ASR с **уже существующей локальной** faster-whisper моделью.
Модели не скачиваются автоматически; ASR inference в этой поставке не проверен на реальной модели.
Никакие платные inference-запросы при разработке не выполнялись.

## Запуск

На этой машине после установки:

```fish
aksorsia desktop          # отдельное приложение; также Aksorsia в меню приложений
aksorsia                 # исходный интерактивный CLI, с данными Aksorsia
aksorsia web              # интерфейс в браузере
aksorsia --version
aksorsia accounts         # локальные профили и разрешение на использование плана
aksorsia swap             # ручной выбор через официальный вход ChatGPT
aksorsia media --help
aksorsia media inspect /path/to/clip.mp4
aksorsia media sample /path/to/clip.mp4 --out /tmp/clip-review --duration 10 --frames 8
```

В приложении: **Workstation → Media lab / ChatGPT accounts / Resources**.
Добавьте файл через Media lab или обычную кнопку вложения. Локальный анализ ничего не отправляет в облако;
**после Send** выбранные кадры и текстовый отчёт передаются вашей модели.
Для просмотра результата нажмите файловую карточку или ссылку агента.

Первый вход: Workstation → ChatGPT accounts → Add a ChatGPT account либо Settings → Models.
Пройдите браузерную авторизацию и выберите модель из каталога, доступного вашему аккаунту.
Aksorsia не копирует credentials из FreeHand/Codex. Управление общими квотами — в
[ChatGPT Settings → Usage](https://chatgpt.com/settings/usage).

### Установка из исходников

Требуется Linux, Python ≥3.10, uv; для мультимедиа FFmpeg/FFprobe; для desktop Node 22.12 или новее + npm.

```sh
cd ~/aksorsia
uv sync --extra dev
cd desktop && npm ci && cd ..
./install-aksorsia.sh
aksorsia desktop
```

Установщик создаёт только Aksorsia-launcher, иконки, desktop entry и два symlink в `~/.aksorsia/skills`.
Существующий `freehand` из uv и пользовательские проекты остаются нетронутыми.
`AKSORSIA_HOME` задаёт альтернативный private state root. `FREEHAND_HOME` извне не используется командой Aksorsia.
Подробности desktop-сборки и установки: [INSTALL](docs/aksorsia/INSTALL.md).

## Ограничения ресурсов и безопасности

- Browser upload ≤24 MiB; project-local import / playback ≤256 MiB.
- Один локальный decoder job в UI, два CPU-потока, ≤120s и ≤24 кадра за запрос, ≤1280px на сторону.
- По умолчанию анализируются первые 30s и 8 кадров: для длинных файлов выбирайте нужный интервал.
- Локальные вложения сохраняются в сессии, а не изменяют оригинал. Удаление сессии использует штатную корзину.
- Только loopback, bearer auth, Host/Origin checks, scoped media tickets, проверка разрешённых файловых корней.
- Никаких autoplay, автоматических загрузок весов или фонового TTS/ASR. Account handoff по умолчанию выключен и требует opt-in.
- **Агент не sandboxed**: у bash остаются ваши права, как в FreeHand. Доверяйте только своим проектам и Skills.
- RSS на панели — Python-сервис, не весь Electron/FFmpeg/ASR. Load и доступная RAM — системные показатели.

## Совместимость и развитие

Сохранены upstream agent loop, контекст, sessions/forks/rewind, Skills/MCP, providers, инструменты bash,
терминалы, snapshots, Git/worktrees, exports, connection settings и основные web/TUI-функции.
Python-пакет `freehand` сохранён как внутреннее ядро для уменьшения конфликтов с upstream.
Внешнее имя приложения и команда — Aksorsia. Версия fork 0.2.0, upstream core 0.1.5.

Автоматический установщик/обновлятор FreeHand **не используется**: `aksorsia update` даёт инструкции Git,
а не заменяет приложение чужим бинарником. Основная ветка — `main` в [Aksorsia](https://github.com/osarikas-itmo/aksorsia).

- [Аккаунты и автоматический OAuth-handoff](docs/aksorsia/ACCOUNTS.md)
- [Архитектура](docs/aksorsia/ARCHITECTURE.md)
- [Мультимодальность и официальные источники](docs/aksorsia/MULTIMODALITY.md)
- [Установка и проверки](docs/aksorsia/INSTALL.md)
- [Получение upstream-обновлений](docs/aksorsia/UPSTREAM.md)
- [UX-аудит и следующие этапы](docs/aksorsia/ROADMAP.md)
- [PROGRESS.md](PROGRESS.md)
- [Исходный README FreeHand](docs/UPSTREAM_README.md), [его документация](docs/usage.md)

Лицензии: [MIT](LICENSE), [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md).

# Aksorsia — ход разработки

## Основа · 2026-12-12

- Отдельный репозиторий `~/aksorsia`, ветка `aksorsia/main`.
- Upstream: microsoft/FreeHand, commit `67a968330f376e5b3791e2778caf27cd908c5781` (0.1.5), MIT.
- Установленный FreeHand, его данные и ZERO FRAME не изменяются.
- Найден оригинальный скин Osarikas через Mojang; источник в `assets/brand/source.json`.
- Проверена актуальная документация OpenAI: Astra поддерживает Audio Understanding и клиентский video_read.
- Реальные платные/подписочные model requests не выполнялись. Авторизацию выполняет пользователь.

## План поставки 0.2

1. Изолированная конфигурация, CLI, брендинг и анимированная голова скина.
2. Ограниченный по ресурсам локальный media engine: metadata, кадры, аудио/QC, отчёты.
3. Native Responses audio + client video_read с проверкой возможностей, без облачного Files API.
4. Мультимедийные вложения и плееры с Range и штатной защитой API.
5. Ручной менеджер ChatGPT аккаунтов, безопасное переключение, честная статистика.
6. Resource dashboard, интеграционный Skill ZERO FRAME без изменения студии.
7. Отдельное desktop-приложение и ярлык; offline/API/browser-тесты и документация.

## Принципы

Сохраняем ядро/интерфейсы upstream; не добавляем автоматическую ротацию аккаунтов,
обход квот, платные API по умолчанию или фиктивные показатели. Внешние медиа — недоверенные данные.
Локальные инструменты не равнозначны полноценному семантическому пониманию аудио/видео.

## Реализация и первые проверки

- Изолированная команда `aksorsia`, home `~/.aksorsia`, защита от выбора `~/.freehand`.
- Локальный FFmpeg engine: metadata, кадры/таймкоды, peak/RMS/clipping/silence; по 2 потока,
  один decoder job в UI, 120s/24 кадра/1280px, без сетевых протоколов и playlist-демультиплексоров.
- Нативные Responses audio/video реализованы как opt-in только для Astra API, протестированы fake API;
  подписочные credentials отвергаются до отправки. Реальные model calls не выполнялись.
- Browser-upload и project-local import, inline audio/video playback с HTTP Range и scoped tickets.
- Менеджер OAuth-регистраций: ручной выбор через OAuth, labels, pin аккаунта на весь turn,
  локальная статистика (не остаток квоты), без ротации аккаунтов.
- Resource dashboard и read-only discovery ZERO FRAME; два дополнительных Skills.
- По просьбе пользователя: настоящая вращающаяся 3D-голова (12 текстурированных плоскостей,
  отдельный hat layer), reduced-motion и пауза в скрытой вкладке. MP4/GIF — dist/previews.
- Предоставленный пользователем знак A из Downloads/aksorsia-logo сохранён отдельно,
  используется для иконки и навигации. Оригиналы пользователя не изменены.
- Реальный Electron/Wayland smoke прошёл; CDP/Electron проверил 3D-вращение, reduced-motion,
  панели, media attachment → model image parts → inline player (3 browser tests).
- Исходные regression checks: 144 passed, 1 skipped. Дополнительные backend tests: 30 passed.
- npm audit: только существующее reviewed upstream-исключение GHSA-c6wh-w8c3-cv3g для build-time glob 7.2.3;
  без непросмотренных advisory. Desktop build-dependencies и 41 updater/release library test прошли.
  Сам upstream updater в Aksorsia отключён.

## Дополнение по аккаунтам и финализация

- По дополнительному запросу Osarikas добавлен **opt-in автоматический OAuth-handoff**.
  Выбирает следующий разрешённый профиль после hard ChatGPT usage limit, проходит официальный
  OAuth выбранного client_id, проверяет scopes/identity и неизменность transcript/config/prompt,
  затем продолжает исходную задачу без искусственного user message.
- Это не бесшумный swap сохранённых токенов: браузерное подтверждение может потребоваться.
  Все профили можно сохранить заранее. Автоматический handoff по умолчанию выключен.
- Исключены transient errors/401/refusal/context overflow, повтор exhausted-профилей,
  API-key/другой billing fallback. При исчерпании выбранного списка — остановка, не цикл.
- Допустимость конкретного quota-based сценария в условиях плана/workspace не гарантируется;
  само наличие нескольких оплаченных подписок не объявляется нарушением. См. ACCOUNTS.md.
- OAuth-handoff протестирован на fake issuer/token endpoint с настоящими PKCE/state/nonce checks;
  Controller resume → fake Responses проверен на отсутствие дополнительного user message.
- Исправлено сохранение локальных media frames в fork сессии; local per-profile usage при fork не удваивается.
- Установлены `~/.local/bin/aksorsia`, `~/.local/share/applications/aksorsia.desktop`, иконка и два Skills.
- Отдельный unpacked desktop собран в `desktop/dist/linux-unpacked/aksorsia-desktop` (около 349 MiB).
  CLI bundle — `desktop/runtime/aksorsia/aksorsia`. Реальный bundled Wayland smoke прошёл.
- Повторная проверка `uv tool list`: оригинальный `freehand-ai 0.1.5` сохранён.

## Итоговая проверка поставки

- Широкий core-прогон в трёх shards: **2284 passed, 5 skipped, 0 failed**
  (777 + 737 + 770 passed; verification.log). Browser tests запускаются отдельно.
- **5/5 browser tests passed** на реальном Chromium/Electron: включая три профиля через UI
  и refresh моделей/готовности чата после завершённого OAuth.
- **33/33 provider tests passed**, Python 3.9 runtime import, pyflakes, diff whitespace checks.
- Native recovery парит video_metadata/video_read outputs без потери wire types/compression.
- Standalone CLI умеет читать реальный MP4 и обнаруживает оба встроенных Skills без symlink.
- Последний standalone Wayland smoke и HTTP identity/assets check прошли с отдельным временным home.
  Безвредные системные Gtk/Vulkan warnings не мешают загрузке/воспроизведению; sandbox не отключался.
- 41 desktop updater/release library tests и build-dependencies прошли; updater fork отключён.
- Git remote `upstream`: fetch разрешён, push URL — DISABLED; публикаций и реальных платных запросов не было.
- Все существенные изменения закоммичены; README, TESTING, ACCOUNTS, MULTIMODALITY и ROADMAP
  отделяют реализованное от непроверенных на реальном аккаунте/ASR функций.

## Ручное управление подписочным входом из терминала

- В установленном CLI `aksorsia accounts` показывает локальный статус разрешения на план,
  помечает повторный email без вывода адресов и сохраняет раздельные регистрации.
- `aksorsia swap [номер]` — явный выбор через штатный OAuth без выхода из остальных профилей.
  При отказе в доступе к плану ранее активный профиль не заменяется. Модель не вызывается.
- Режим ChatGPT для новых сессий настраивается через `auth: chatgpt` в настройках Aksorsia.
  В режиме приложения подписочный вход ограничен официальным адресом Responses.
- 26 тестов CLI и авторизации прошли с изолированными данными и локальным OAuth-сервером.
  Это изменение исходников и установленной команды; готовый desktop-бинарник не пересобирался.

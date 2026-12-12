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

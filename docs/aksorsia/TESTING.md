# QA 0.2.0 · 2026-12-12

Никакие платные inference-запросы и реальные OAuth-аккаунты пользователя не использовались.
Локальные реальные файлы H.264/AAC/WAV декодируются системным FFmpeg.
Тестовые OAuth issuer/Responses endpoints — только 127.0.0.1.

## Проверки

- Core FreeHand + Aksorsia: upstream-recommended 3-way shard execution; итог ниже в PROGRESS.md.
  Во время работы найдены и исправлены branding/version contract tests, изоляция
  frozen MCP home и совместимость Controller submit с исходными callbacks.
- 5 реальных CDP/Electron Chromium browser tests: 3D head + reduced motion; страницы Workstation;
  video upload → 8 image inputs → model fake response → inline video; hard-limit receipt;
  сохранение handoff policy для трёх профилей через UI.
- Реальные range requests: 206/suffix/416, scoped tickets, чужие/неразрешённые пути и API без bearer.
- Native media: реальный локальный decode и fake Responses replay, compression .05 сохранён,
  native types не превращаются в function-call outputs. Subscription guard проверен до network request.
- Accounts: отдельные client registrations одинакового subject, refresh serialization,
  token secrecy в UI, account pin на turn, local usage scope.
- Handoff: opt-in, selected client_id через fake OAuth с PKCE/state/nonce, identity/scopes validation,
  отсутствие смены на errors/refusal/401, отсутствие retry cycle, изменённый context/config отменяет resume,
  Controller продолжает без нового искусственного user message.
- Fork: локальные кадры остаются после удаления исходной сессии, per-account usage не удваивается.
- `pyflakes src tests .github/scripts`, `git diff --check`.
- Python 3.9 isolated stdlib-only runtime import (включая media).
- Desktop `test:build-deps`, 41 updater/release library unit tests (upstream auto-updater отключён).
- npm audit: нет unreviewed advisories; upstream-reviewed build-time glob 7.2.3 exception
  GHSA-c6wh-w8c3-cv3g остаётся. Не заявляется «ноль уязвимостей».
- Source и bundled standalone desktop Wayland smoke, sandbox не отключён.
- `uv tool list`: оригинальный `freehand-ai 0.1.5` сохранился.

## Что ещё требует пользовательской проверки

Реальная авторизация и каталог Astra конкретных аккаунтов, реальный quota error и OAuth handoff,
реальное качество модельного анализа медиа, optional ASR inference на выбранной локальной модели,
пакеты для других Linux/Mac/Windows и перенос unpacked binary на другую систему.
Fake API доказывает корректность клиента по проверенному контракту, но не реальную доступность
платной функции или разрешённость всех автоматизаций в условиях конкретного плана.

## Артефакты

- `dist/previews/aksorsia-head-3d.mp4`, `.gif` — вращающаяся 3D-голова.
- `dist/previews/aksorsia-workstation.png`, `aksorsia-accounts.png`, `aksorsia-media-review.png`.
- `desktop/dist/linux-unpacked/aksorsia-desktop` — собранное отдельное приложение.
- На этой машине логи прогонов: `/tmp/aksorsia-downloads/` (временные, не часть релиза).

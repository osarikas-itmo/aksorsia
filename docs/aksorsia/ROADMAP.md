# UX-аудит и направление развития

## Что уже хорошо в текущем FreeHand и сохранено

У upstream уже есть editable context, session search/forks/rewind, queued messages, named connections,
Skills/MCP, Git worktrees, terminals, activity and service health. Переписывать это было бы регрессией,
а не улучшением. Собственные автоматические compaction/approval/plan modes не навязываются модели.

## Найденные пробелы → реализованные улучшения

| Пробел | Решение Aksorsia |
|---|---|
| Binary attachments в браузере требуют path, audio/video не проигрываются | Bounded upload/import + inline players/Range |
| Provider поддерживает images, но не native media loop | Локальные кадры/QC + opt-in native audio/client video |
| Несколько OAuth records есть, но UI выбора нет | Официальный picker с labels и повторной авторизацией |
| Credentials могут смениться между вызовами одного turn | Account pin на весь turn, без автопереключения при квоте |
| Один subject может перезаписать иную client registration | Отдельный ключ по subject/client registration |
| Остаток квоты легко спутать со статистикой клиента | Явное «недоступно», link ChatGPT Usage, local-only tokens |
| Нет лёгкого resource view рядом с медиа | RAM, RSS, load, disk, active turns; ограничения декодера |
| Клиент нельзя безопасно развивать отдельно от установки | Собственный home/CLI/appId/userData/menu; upstream remote |
| Визуальный стиль generic и handwritten | Собственный знак A, graphite/mineral palette, 3D skin head |

## Следующие этапы (не выданы за готовые)

1. Более крупные browser uploads потоковым multipart/resumable transport вместо base64 JSON.
2. Media timeline с выбором кадров/временного диапазона, waveform и region comments прямо в чате.
3. Content-addressed media cache и дедупликация между сессиями с безопасным GC.
4. ASR task queue с отменой и реальными тестами на согласованной локальной модели.
5. Per-session resource attribution для FFmpeg/ASR/process trees, а не только Python RSS.
6. Явное context-media budget view: размер кадров/audio replay и ручное освобождение контекста.
7. Более плотная интеграция ZERO FRAME job/status/artifact API после изучения актуальных studio contracts;
   существующие студийные проекты/базы сейчас не изменяются.
8. Переносимые AppImage/deb builds после широкого тестирования на других Linux-системах.
9. Переоценка native media для подписки, **только если официальные ограничения OpenAI изменятся**.

Принцип: делать прозрачные инструменты для пользователя и агента, а не скрытые решения за модель.

# Архитектура и совместимость

Aksorsia сохраняет Python-пакет `freehand` как upstream-ядро, а самостоятельную точку
входа и дополнительные функции размещает в `aksorsia`. Публичная команда — только `aksorsia`.
В исходниках сохранены MIT и Microsoft copyright; изменения Aksorsia — Osarikas.

Свой каталог состояния — `~/.aksorsia` (или `AKSORSIA_HOME`); FreeHand не импортирует
и не переносит секреты автоматически. Подпроцессы получают тот же изолированный home.
Рабочие проекты изменяются только по задачам пользователя, не установщиком.

Расширения: stateless media engine в runtime (stdlib + внешние FFmpeg/FFprobe),
защищённые HTTP endpoints в сервере upstream, UI без сборки, отдельный desktop shell.
CPU-декодирование, максимум два потока FFmpeg, ограниченные интервалы/размеры.
ZERO FRAME: read-only discovery + Skill, без автоматического запуска моделей TTS/ASR.

Обновления: `git fetch upstream`, отдельная интеграционная ветка, merge upstream/main,
проверки, затем merge в aksorsia/main. Не использовать upstream self-updater: он заменяет
приложение FreeHand. Публикация/remote origin не настроены, push не выполняется.

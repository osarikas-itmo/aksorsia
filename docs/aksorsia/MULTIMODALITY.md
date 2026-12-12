# Мультимодальность: проверенные возможности и границы

Исследовано 2026-12-12 прямым HTTPS-чтением актуальной официальной документации OpenAI.
Исходники FreeHand изучены на `67a968330f376e5b3791e2778caf27cd908c5781`.

## Источники

1. [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra):
   ID `gpt-6.3-astra`, input text/image/audio, text output, native `video_read`.
2. [Audio understanding](https://developers.openai.com/api/docs/guides/audio-understanding):
   `input_audio` с file_id или inline `audio_url`; WAV/MP3/M4A/WebM/Ogg/PCM.
3. [Video understanding](https://developers.openai.com/api/docs/guides/tools-video-understanding):
   `input_video_reference`, `video_metadata_call`, `video_read_call`, соответствующие outputs.
   Server execution требует Files API; client execution позволяет хранить исходник локально.
4. [OSS Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source):
   dynamic registration, стабильный host ID, PKCE/state/nonce, официальные public API.
5. [Preview limitations](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations):
   **audio/video input, Files upload и transcription не поддержаны подписочной авторизацией**.
6. [Accounts and sessions](https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions):
   разные регистрации даже с одинаковым email, повторный OAuth выбранного client_id,
   сериализация refresh и ссылка на usage settings.
7. [Models and inference](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference):
   актуальный каталог аккаунта через `/v1/models`, `store:false`, `stream:true`,
   `https://api.openai.com/v1/responses`, не backend-api ChatGPT.

Не сделан вывод, что поддержка Astra автоматически даёт право отправлять медиа подписочным токеном.
Это явно неверно согласно пункту 5. Ни скрытые endpoints, ни заимствованные Codex-токены не используются.

## Локальный режим (по умолчанию)

1. Файл копируется в private session attachments, проверяется FFprobe.
2. Только указанный интервал декодируется FFmpeg; whitelisted local protocols и demuxers,
   shell не используется. Кадры и метаданные сохраняются для повторной проверки.
3. Извлекаются JPEG с timestamps. Аудио приводится к mono 16kHz PCM для peak/RMS/clipping/silence.
4. После Send кадры передаются как image inputs, QC как обычный текст. Видео целиком и аудиоданные
   в подписочный запрос не отправляются.
5. Агент может через CLI выбрать другой интервал и посмотреть дополнительные кадры в контексте.
   Skill объясняет, что путь к картинке не равнозначен увиденному изображению.

Лимиты Aksorsia намеренно ниже API-лимитов: 120s/24 кадра/1280px, один UI decoder job,
два CPU-потока, decode timeout. Это подходит для 16 GiB RAM/iGPU и предотвращает загрузку больших моделей.

**Не реализовано локально:** универсальное смысловое распознавание звуков, автоматическая визуальная
оценка движения по всем кадрам, гарантированная проверка каждого фрагмента длинного ролика.
ASR — необязательный адаптер `faster-whisper`, CPU int8/2 threads, local_files_only, требуется локальная модель.
На реальной ASR-модели inference не запускался. Нельзя называть signal QC Audio Understanding.

## Нативный режим (отдельный API opt-in, не подписка)

Реализация готова для отдельно разрешённой API-конфигурации, но реальным платным API не проверялась.
В UI по умолчанию нет кнопки, которая случайно включает платный режим.

При явно согласованном использовании API настройки соединения/новой сессии:

```json
{
  "provider": "openai-responses",
  "auth": "api_key",
  "api_base": "https://api.openai.com/v1",
  "api_key_env": "OPENAI_API_KEY",
  "model": "gpt-6.3-astra",
  "native_media": true
}
```

Secret передаётся через environment/штатный secret store, не JSON в репозитории.
`media-prepare` с `mode:native` доступен только на защищённом API и проверяет конфигурацию.
Audio нормализуется в bounded inline WAV. Video получает session-local opaque `video_id`;
локальный путь не отправляется как video reference. Агент исполняет native reads, возвращает результаты
в порядке вызовов и повторяет stateless запрос с encrypted reasoning. `compression` сохраняется при replay.
Декодируются только запрошенные разрешённые локальные attachments, не произвольные пути модели.
WebSocket steering отключается для native media: HTTP/SSE — проверенный путь.

При ошибке декодирования возвращается краткая безопасная ошибка без private path/decoder stderr.
Более длинные видео следует читать целевыми интервалами. Нативный `store:false` не отменяет передачи
кадров/звука OpenAI и обработки сервисом. Не включайте API без отдельного согласия.

## Проверки

Тесты генерируют реальный H.264/AAC MP4 и читают его FFmpeg. Fake Responses проверяет
native read → frames/audio result → следующий запрос → ответ, без обращений к OpenAI.
Browser test отправляет локальный MP4, проверяет image parts в fake request и воспроизводимый inline video.
Реальный запрос к GPT-6.3 Astra и реальная OAuth-авторизация остаются пользовательской проверкой.

## Аккаунты и лимиты: дополнительная проверка

По дополнительному запросу Osarikas проверены 2026-12-12:
- [Terms of Use](https://openai.com/policies/terms-of-use/): запрещено
  “circumventing any rate limits or restrictions”.
- [Services Agreement](https://openai.com/policies/services-agreement/), Restrictions:
  запрещено “violate or circumvent Usage Limits or otherwise configure the Services to avoid Usage Limits”.
- [Account switching](https://help.openai.com/en/articles/20001068-use-multiple-accounts-with-account-switching):
  несколько собственных аккаунтов поддерживаются; subscriptions/settings не объединяются.
- [SIWC UI/UX guidelines](https://developers.openai.com/siwc/ui-ux-guidelines):
  при лимите показать usage-limit state и Manage usage, не менять billing path молча.

Бесшумная подмена сохранённых токенов по исчерпанию лимита не реализуется. Задача останавливается,
контекст сохраняется, пользователь может открыть официальное управление квотой или вручную управлять
аккаунтами. Никаких обещаний, что ручная смена разрешает обходить общие ограничения сервиса.
Перед продолжением существующего контекста с другим аккаунтом UI предупреждает о передаче этой истории
выбранной регистрации/workspace; переключение само по себе не запускает inference.

Уточнение: само использование нескольких самостоятельно оплаченных подписок не объявляется здесь нарушением.
Документы разрешают несколько регистраций, но отдельного однозначного разъяснения сценария автоматической
смены после quota-error не найдено. Aksorsia не выдаёт это техническое исследование за юридическое заключение.
Текущая версия гарантирует официальный ручной выбор, сохранение задач и соблюдение отказов каждого аккаунта;
автоматический официальный OAuth-handoff реализован позднее по явному запросу пользователя и выключен по умолчанию.
Подробности: [ACCOUNTS](ACCOUNTS.md).

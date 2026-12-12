---
name: zero-frame
description: Discover the local ZERO FRAME animation and speech toolchain without changing its projects or starting models.
---
# ZERO FRAME bridge

This is discovery/instructions, not a second animation engine or automatic service launcher.
Read the studio's current instructions and API before issuing commands. Never copy its private data or voices into Aksorsia.

Expected local locations (check existence, do not assume):
- `~/zero-frame-studio/README.md`, `AGENTS.md`, `tools/render.py`, `tools/qc.py`, `skills/`.
- `~/zero-frame-engine/README.md`, `src/index.ts`, `catalog/components.json`.
- `~/voice-studio/API.md`, `docs/PRODUCTION.md`, `run`.

The original studio tools support targeted CPU renders, QC, and a production speech contract.
Examples, only on the person's requested source/project:

```sh
python ~/zero-frame-studio/tools/render.py /path/to/scene.ts --out /tmp/review.mp4 --start 2 --duration 2 --width 540
python ~/zero-frame-studio/tools/qc.py /tmp/review.mp4 --out /tmp/review-qc.json
aksorsia media sample /tmp/review.mp4 --out /tmp/review-frames --duration 2 --frames 8
```

Use the media-review skill to actually inspect frames. QC success is not a visual/acting review.
Do not start Voice Studio, download weights or run GPU/TTS/ASR jobs merely to discover the integration.
On 16 GiB RAM, unload speech generation before ASR; do not run both concurrently by default.
The existing studio has its own Skills; consult those instead of duplicating its production recipes.

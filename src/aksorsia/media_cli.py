"""Offline media utilities; no network or model downloads."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from freehand.runtime import media


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="aksorsia media", description="Local media analysis. Never calls a paid API.")
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("inspect", help="read local audio/video metadata")
    p.add_argument("file", type=Path)
    p = sub.add_parser("sample", help="sample timestamped video frames and measure audio signal")
    p.add_argument("file", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--duration", type=float, default=30)
    p.add_argument("--frames", type=int, default=8)
    p = sub.add_parser("transcribe", help="CPU ASR with an existing local faster-whisper model; no downloads")
    p.add_argument("file", type=Path)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--language", default="ru")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--duration", type=float, default=30)
    args = parser.parse_args(argv)
    try:
        if args.action == "inspect":
            result = media.probe(args.file)
        elif args.action == "sample":
            result = media.sample(args.file, args.out, args.start, args.duration, args.frames)
        else:
            if not args.model.is_dir():
                raise media.MediaError("Provide an existing local faster-whisper model directory.")
            try:
                from faster_whisper import WhisperModel
            except ImportError:
                raise media.MediaError("Install optional ASR support with: uv sync --extra asr") from None
            import tempfile
            with tempfile.TemporaryDirectory(prefix="aksorsia-asr-") as temp:
                p = Path(temp) / "clip.wav"
                meta = media.probe(args.file)
                start = media.number(args.start, 0, meta["duration_seconds"] - .0125, "start")
                duration = min(args.duration, meta["duration_seconds"] - start)
                p.write_bytes(media.audio(args.file, start, duration))
                model = WhisperModel(str(args.model.resolve()), device="cpu", compute_type="int8",
                                     cpu_threads=2, num_workers=1, local_files_only=True)
                segments, info = model.transcribe(str(p), language=args.language, beam_size=1, vad_filter=True)
                result = {"language": info.language, "source": "local ASR, not native audio understanding",
                          "segments": [{"start": s.start + start, "end": s.end + start, "text": s.text}
                                       for s in segments]}
            args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except media.MediaError as exc:
        parser.error(str(exc))
    return 2

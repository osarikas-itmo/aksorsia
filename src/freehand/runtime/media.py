"""Bounded, offline media decoding and client-side Responses video reads. Stdlib/Python 3.9+."""
from __future__ import annotations

import array
import base64
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

AUDIO = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg",
         ".flac": "audio/flac", ".aac": "audio/aac", ".opus": "audio/ogg"}
VIDEO = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime", ".mkv": "video/x-matroska",
         ".m4v": "video/mp4", ".ogv": "video/ogg"}
MIME = {**AUDIO, **VIDEO}
MAX_FILE = 256 * 1024 * 1024
MAX_FRAMES = 24
MAX_SIDE = 1280
MAX_SECONDS = 120.0
MAX_RESULT = 24 * 1024 * 1024
FORMATS = "mov,matroska,webm,mp3,wav,ogg,flac,aac"
MARKER = re.compile(r"\[\[aksorsia-media:([a-f0-9]{32})\]\]")


class MediaError(ValueError):
    pass


def number(value: Any, low: float, high: float, label: str) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise MediaError(f"Invalid {label}.") from None
    if not math.isfinite(n) or not low <= n <= high:
        raise MediaError(f"{label} must be between {low:g} and {high:g}.")
    return n


def run(tool: str, args: list[str], timeout: float = 30) -> bytes:
    exe = shutil.which(tool)
    if not exe:
        raise MediaError(f"Install {tool} to enable local media analysis.")
    # No shell, no remote protocols, bounded output via temporary file and process timeout.
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        try:
            proc = subprocess.Popen([exe, *args], stdin=subprocess.DEVNULL, stdout=output, stderr=errors)
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise MediaError("Media decoding timed out; choose a shorter interval.") from None
            size = output.tell()
            if size > MAX_RESULT:
                raise MediaError("Decoded result exceeds 24 MiB; choose a shorter interval.")
            if proc.returncode:
                raise MediaError("The local decoder could not read this media format.")
            output.seek(0)
            return output.read(MAX_RESULT + 1)
        except OSError:
            raise MediaError("Could not start the local media decoder.") from None


def source(path: Path) -> Path:
    path = path.expanduser().resolve()
    if not path.is_file() or path.suffix.lower() not in MIME:
        raise MediaError("Select a supported local audio or video file.")
    if path.stat().st_size > MAX_FILE:
        raise MediaError("Media is limited to 256 MiB per file.")
    return path


def probe(path: Path) -> dict[str, Any]:
    path = source(path)
    raw = run("ffprobe", ["-v", "error", "-protocol_whitelist", "file,pipe", "-format_whitelist", FORMATS,
                          "-show_entries", "format=duration:stream=codec_type,codec_name,duration,width,height,avg_frame_rate,sample_rate,channels:stream_disposition=attached_pic",
                          "-of", "json", str(path)])
    try:
        data = json.loads(raw)
        streams = data.get("streams") or []
        video = next((s for s in streams if s.get("codec_type") == "video"
                      and not (s.get("disposition") or {}).get("attached_pic")), {})
        audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
        duration = float(data.get("format", {}).get("duration") or video.get("duration") or audio.get("duration") or 0)
        fraction = str(video.get("avg_frame_rate") or "0/1").split("/")
        fps = float(fraction[0]) / (float(fraction[1]) or 1) if len(fraction) == 2 else float(fraction[0])
    except (ValueError, KeyError, TypeError):
        raise MediaError("The media metadata could not be decoded.") from None
    if not math.isfinite(duration) or duration <= 0 or duration > 7 * 86400:
        raise MediaError("Media duration is missing or outside the supported range.")
    return {"duration_seconds": duration, "width": int(video.get("width") or 0),
            "height": int(video.get("height") or 0), "source_fps": fps, "has_audio": bool(audio),
            "has_video": bool(video), "audio_codec": audio.get("codec_name"),
            "video_codec": video.get("codec_name"), "sample_rate": int(audio.get("sample_rate") or 0),
            "channels": int(audio.get("channels") or 0), "size_bytes": path.stat().st_size}


def decode_args(path: Path, start: float) -> list[str]:
    return ["-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2", "-filter_threads", "1",
            "-protocol_whitelist", "file,pipe", "-format_whitelist", FORMATS, "-ss", str(number(start, 0, 604800, "start")), "-i", str(source(path))]


def frame(path: Path, at: float, width: int = 768, height: int = 768,
          crop: dict[str, Any] | None = None) -> bytes:
    width = int(number(width, 16, MAX_SIDE, "frame width"))
    height = int(number(height, 16, MAX_SIDE, "frame height"))
    filters = []
    if crop:
        x = int(number(crop.get("x", 0), 0, 16384, "crop x"))
        y = int(number(crop.get("y", 0), 0, 16384, "crop y"))
        w = int(number(crop.get("width"), 1, 16384, "crop width"))
        h = int(number(crop.get("height"), 1, 16384, "crop height"))
        filters.append(f"crop={w}:{h}:{x}:{y}")
    filters.append(f"scale={width}:{height}:force_original_aspect_ratio=decrease")
    return run("ffmpeg", [*decode_args(path, at), "-map", "0:v:0", "-frames:v", "1", "-vf", ",".join(filters),
                          "-threads", "2", "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "pipe:1"])


def audio(path: Path, start: float, duration: float, pcm: bool = False) -> bytes:
    duration = number(duration, .0125, MAX_SECONDS, "audio interval")
    return run("ffmpeg", [*decode_args(path, start), "-t", str(duration), "-map", "0:a:0", "-vn", "-ac", "1",
                          "-ar", "16000", "-c:a", "pcm_s16le", "-f", "s16le" if pcm else "wav", "pipe:1"])


def data_url(mime: str, data: bytes) -> str:
    return "data:" + mime + ";base64," + base64.b64encode(data).decode("ascii")


def audio_qc(path: Path, start: float = 0, duration: float = 30) -> dict[str, Any]:
    samples = array.array("h", audio(path, start, duration, pcm=True))
    if os.sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        raise MediaError("The selected interval contains no audio samples.")
    peak = max(abs(s) for s in samples) / 32768
    rms = math.sqrt(sum((s / 32768) ** 2 for s in samples) / len(samples))
    bins = max(1, len(samples) // 160)
    silent = sum(all(abs(s) < 328 for s in samples[i:i + 160]) for i in range(0, len(samples), 160))
    return {"analyzed_seconds": len(samples) / 16000, "start_seconds": start,
            "peak_dbfs": round(20 * math.log10(max(peak, 1e-10)), 2),
            "rms_dbfs": round(20 * math.log10(max(rms, 1e-10)), 2),
            "clipped_samples": sum(abs(s) >= 32760 for s in samples),
            "silence_fraction": round(min(1, silent / bins), 4),
            "note": "Signal measurements, not transcription, emotion recognition or semantic understanding."}


def sample(path: Path, output: Path, start: float = 0, duration: float = 30, count: int = 8) -> dict[str, Any]:
    meta = probe(path)
    start = number(start, 0, max(0, meta["duration_seconds"] - .001), "start")
    duration = min(number(duration, .0125, MAX_SECONDS, "interval"), meta["duration_seconds"] - start)
    count = int(number(count, 1, MAX_FRAMES, "frame count"))
    output.mkdir(parents=True, exist_ok=True, mode=0o700)
    result: dict[str, Any] = {"metadata": meta, "start_seconds": start, "duration_seconds": duration,
                              "frames": [], "limitations": ["Sparse frames can miss short events and motion defects."]}
    if meta["has_video"]:
        for i in range(count):
            at = start + duration * i / count
            p = output / f"frame-{i:03}.jpg"
            p.write_bytes(frame(path, at))
            result["frames"].append({"timestamp_seconds": round(at, 6), "path": str(p.resolve())})
    if meta["has_audio"]:
        result["audio_qc"] = audio_qc(path, start, duration)
        result["limitations"].append("Audio QC is not speech/sound understanding. Use a configured local ASR model.")
    (output / "report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def expand(root: Path, text: str, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Only explicit prepared, session-owned attachments become multimodal context."""
    parts = []
    keys = list(dict.fromkeys(MARKER.findall(text)))
    if len(keys) > 8:
        raise MediaError("Attach at most eight media files per message.")
    for key in keys:
        folder = (root / "attachments" / key).resolve()
        if folder.parent != (root / "attachments").resolve():
            raise MediaError("Invalid media attachment.")
        try:
            manifest = json.loads((folder / "manifest.json").read_text())
        except (OSError, ValueError):
            raise MediaError("Media attachment is unavailable; attach it again.") from None
        if manifest.get("mode") == "native":
            if cfg.get("native_media") is not True or cfg.get("provider", "openai-responses") != "openai-responses":
                raise MediaError("Native media requires an explicitly enabled Responses API connection.")
            if not str(cfg.get("model", "")).startswith("gpt-6.3-astra"):
                raise MediaError("Native media is currently documented only for GPT-6.3 Astra.")
            p = (folder / manifest["file"]).resolve()
            if p.parent != folder:
                raise MediaError("Invalid attachment file.")
            if p.suffix.lower() in VIDEO:
                parts.append({"type": "input_video_reference", "execution": "client", "video_id": key})
            else:
                meta = probe(p)
                if meta["duration_seconds"] > MAX_SECONDS:
                    raise MediaError("Select at most 120 seconds of native audio per attachment.")
                parts.append({"type": "input_audio", "audio_url": data_url("audio/wav", audio(
                    p, 0, meta["duration_seconds"]))})
        else:
            report = manifest["report"]
            for f in report.get("frames", []):
                p = Path(f["path"]).resolve()
                if p.parent != folder:
                    raise MediaError("Invalid attachment frame.")
                parts += [{"type": "input_text", "text": f"Video frame at {f['timestamp_seconds']:.3f} seconds"},
                          {"type": "input_image", "image_url": data_url("image/jpeg", p.read_bytes())}]
    if sum(len(str(p.get("image_url") or p.get("audio_url") or "")) for p in parts) > MAX_RESULT:
        raise MediaError("Prepared media exceeds the 24 MiB context budget; use fewer or smaller frames.")
    return parts


def video_result(call: dict[str, Any], root: Path) -> dict[str, Any]:
    kind = str(call.get("type", ""))
    out: dict[str, Any] = {"type": kind + "_output", "call_id": call.get("call_id"), "execution": "client"}
    if kind == "video_read_call":
        out["status"] = "completed"
    try:
        key = str(call.get("video_id") or "")
        if not re.fullmatch(r"[a-f0-9]{32}", key):
            raise MediaError("Unknown video reference.")
        folder = (root / "attachments" / key).resolve()
        if folder.parent != (root / "attachments").resolve():
            raise MediaError("Unknown video reference.")
        manifest = json.loads((folder / "manifest.json").read_text())
        p = (folder / manifest["file"]).resolve()
        if p.parent != folder or manifest.get("mode") != "native":
            raise MediaError("Unknown video reference.")
        meta = probe(p)
        if kind == "video_metadata_call":
            out["output"] = {k: meta[k] for k in ("duration_seconds", "width", "height", "source_fps", "has_audio")}
            return out
        start = number(call.get("start_seconds"), 0, meta["duration_seconds"], "start")
        end = number(call.get("end_seconds"), start + .0125, meta["duration_seconds"], "end")
        if end - start > MAX_SECONDS:
            raise MediaError("Request at most 120 seconds per read.")
        modalities = call.get("modalities") or ["frames"]
        if not isinstance(modalities, list) or set(modalities) - {"frames", "audio"}:
            raise MediaError("Unsupported video modalities.")
        output: dict[str, Any] = {}
        if "frames" in modalities:
            spec = call.get("frames") or {}
            fps = number(spec.get("fps", 1), .01, 30, "frame rate")
            count = math.ceil((end - start) * fps - 1e-9)
            if count > MAX_FRAMES:
                raise MediaError("Request at most 24 frames per read; shorten the interval or lower fps.")
            size = spec.get("size") or {"width": 768, "height": 768}
            output["frames"] = [{"timestamp_seconds": start + i / fps, "image_url": data_url(
                "image/jpeg", frame(p, start + i / fps, size["width"], size["height"], spec.get("crop")))}
                for i in range(count)]
        if "audio" in modalities and meta["has_audio"]:
            output["audio"] = {"start_seconds": start, "audio_url": data_url("audio/wav", audio(p, start, end - start))}
        if len(json.dumps(output)) > MAX_RESULT:
            raise MediaError("Read result is too large; request a shorter interval.")
        out["output"] = output
    except (MediaError, OSError, ValueError, KeyError, TypeError):
        # Untrusted model requests must not expose decoder errors or private local paths.
        out["output"] = "Media read unavailable or exceeds local limits (120 seconds, 24 frames, 1280px). " \
                        "Request a shorter interval or smaller frames; the original file must remain available."
    return out

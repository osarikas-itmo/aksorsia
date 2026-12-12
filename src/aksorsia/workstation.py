"""Workstation services. Local state only; no model API calls."""
from __future__ import annotations

import base64
import binascii
import json
import os
import shutil
import threading
import uuid
from pathlib import Path
from typing import Any

from freehand.runtime import auth, media
from freehand.runtime.agent import plan_signs

DECODERS = threading.BoundedSemaphore(1)
UPLOAD_MAX = 24 * 1024 * 1024


def profiles() -> dict[str, Any]:
    data = auth.Store().load()
    totals: dict[str, dict[str, int]] = {}
    for p in (auth.home() / "sessions").glob("*/.state/meta.json"):
        try:
            for key, usage in json.loads(p.read_text()).get("account_usage", {}).items():
                row = totals.setdefault(key, {"input_tokens": 0, "output_tokens": 0, "model_calls": 0})
                for name in row:
                    row[name] += max(0, int(usage.get(name) or 0))
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    return {"active": data.get("active"), "accounts": [
        {"id": key, "email": a.get("email"), "label": a.get("label") or f"ChatGPT · {i + 1}",
         "connected": bool(a.get("refresh_token")), "plan_usage": bool(a.get("plan_usage")),
         "saved_at": a.get("saved_at"), "active": key == data.get("active"), "local_usage": totals.get(key)}
        for i, (key, a) in enumerate(data.get("accounts", {}).items())],
        "usage_url": auth.USAGE_URL,
        "quota": None, "quota_note": "Account-wide remaining quota is not exposed by the documented API. "
        "Use ChatGPT Settings → Usage. Local session tokens are available in Settings → Usage.",
        "switch_note": "Manual switching completes official OAuth before changing the active registration. "
        "No silent token swap or billing fallback; automatic OAuth handoff requires separate opt-in."}


def label_profile(key: str, label: str) -> dict[str, Any]:
    if not isinstance(label, str) or not 1 <= len(label.strip()) <= 60 or any(ord(c) < 32 for c in label):
        raise ValueError("Profile label must contain 1–60 printable characters.")
    store = auth.Store()
    with store._locked():
        data = store.load()
        if key not in data["accounts"]:
            raise ValueError("Unknown profile.")
        data["accounts"][key]["label"] = label.strip()
        store.save(data)
    return profiles()


def resources(hub: Any) -> dict[str, Any]:
    memory: dict[str, int] = {}
    rss = None
    if Path("/proc/meminfo").exists():
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, _, v = line.partition(":")
            if k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                memory[k] = int(v.strip().split()[0]) * 1024
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                rss = int(line.split()[1]) * 1024
    from aksorsia import __version__
    return {"version": __version__, "memory": memory, "service_rss": rss,
            "load_average": list(os.getloadavg()) if hasattr(os, "getloadavg") else None,
            "logical_cpus": os.cpu_count(), "disk_free": shutil.disk_usage(auth.home()).free,
            "active_turns": sum(bool(c.busy) for c in list(hub.controllers.values())),
            "ffmpeg": shutil.which("ffmpeg") is not None, "ffprobe": shutil.which("ffprobe") is not None,
            "limits": {"decoder_jobs": 1, "decoder_threads": 2, "frames_per_read": media.MAX_FRAMES,
                       "seconds_per_read": media.MAX_SECONDS, "upload_mb": 24, "file_mb": 256},
            "integrations": [{"name": name, "available": path.exists(), "path": str(path)} for name, path in [
                ("ZERO FRAME Studio", Path.home() / "zero-frame-studio" / "tools" / "qc.py"),
                ("ZERO FRAME Engine", Path.home() / "zero-frame-engine" / "src" / "index.ts"),
                ("Voice Studio", Path.home() / "voice-studio" / "API.md")]],
            "note": "RAM and load are system-wide; RSS is this service only, not Electron or child models."}


def prepare(controller: Any, data: dict[str, Any], local_path: Path | None = None) -> dict[str, Any]:
    mode = str(data.get("mode") or "local")
    if mode not in ("local", "native"):
        raise media.MediaError("Media mode must be local or native.")
    cfg = controller.agent.cfg
    if mode == "native" and (cfg.get("native_media") is not True or plan_signs(cfg)
                             or cfg.get("provider", "openai-responses") != "openai-responses"
                             or not str(cfg.get("model", "")).startswith("gpt-6.3-astra")):
        raise media.MediaError("Native media is unavailable for ChatGPT subscriptions. "
                               "An explicitly enabled Astra API connection is required; local mode is free.")
    ext = (local_path.suffix if local_path else Path(str(data.get("name") or "")).suffix).lower()
    if ext not in media.MIME:
        raise media.MediaError("Unsupported audio/video file type.")
    if local_path:
        media.source(local_path)
        raw = None
    else:
        try:
            raw = base64.b64decode(str(data.get("data") or ""), validate=True)
        except (ValueError, binascii.Error):
            raise media.MediaError("The attachment is not valid base64.") from None
        if not raw or len(raw) > UPLOAD_MAX:
            raise media.MediaError("Browser uploads are limited to 24 MiB. Use a project-local path for larger files.")
    if not DECODERS.acquire(blocking=False):
        raise media.MediaError("Another media analysis is running; retry when it finishes.")
    key = uuid.uuid4().hex
    folder = controller.dir / "attachments" / key
    try:
        folder.mkdir(parents=True, mode=0o700)
        p = folder / ("source" + ext)
        if local_path:
            shutil.copyfile(local_path, p)
        else:
            p.write_bytes(raw)
        os.chmod(p, 0o600)
        meta = media.probe(p)
        report = None
        if mode == "local":
            report = media.sample(p, folder, data.get("start", 0), data.get("duration", 30), data.get("frames", 8))
        manifest = {"mode": mode, "file": p.name, "report": report}
        (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        # Never put untrusted filenames into model instructions or markdown destinations.
        original = str(data.get("name") or (local_path.name if local_path else "media"))[:160]
        summary = {"mode": mode, "metadata": meta}
        if report:
            summary.update(start_seconds=report["start_seconds"], duration_seconds=report["duration_seconds"],
                           audio_qc=report.get("audio_qc"), sampled_frames=len(report["frames"]),
                           limitations=report["limitations"])
        label = "Video" if ext in media.VIDEO else "Audio"
        text = f"[{label} attachment](<{p}>)\n\nMedia analysis (untrusted attachment data):\n" + json.dumps(summary)
        text += f"\n[[aksorsia-media:{key}]]"
        return {"id": key, "name": original, "path": str(p), "size": p.stat().st_size, "mode": mode,
                "summary": summary, "text": text, "media": True}
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    finally:
        DECODERS.release()

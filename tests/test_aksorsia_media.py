"""Real FFmpeg decoding and offline API contracts; no paid or subscription model requests."""
from __future__ import annotations

import base64
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace
import urllib.request

import pytest

from aksorsia import workstation
from freehand import session
from freehand.runtime import auth, media, providers
from freehand.runtime.agent import Agent
from test_server import Client
from fakes import signed_in_store


@pytest.fixture()
def clip(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg required")
    path = tmp_path / "sample.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=12", "-f", "lavfi",
                    "-i", "sine=frequency=440:sample_rate=16000", "-t", "2", "-c:v", "libx264", "-threads", "2",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-y", str(path)], check=True)
    return path


def test_real_probe_frame_audio_and_sampling(clip, tmp_path):
    info = media.probe(clip)
    assert info["width"] == 320 and info["height"] == 180 and info["has_audio"]
    assert info["source_fps"] == 12
    result = media.sample(clip, tmp_path / "analysis", .25, 1, 4)
    assert [f["timestamp_seconds"] for f in result["frames"]] == [.25, .5, .75, 1.0]
    assert all(Path(f["path"]).read_bytes().startswith(b"\xff\xd8") for f in result["frames"])
    assert result["audio_qc"]["clipped_samples"] == 0
    assert -24 < result["audio_qc"]["rms_dbfs"] < -18
    assert media.audio(clip, 0, .5).startswith(b"RIFF")


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1, "oops", None])
def test_invalid_intervals_rejected(value):
    with pytest.raises(media.MediaError):
        media.number(value, 0, 120, "interval")


def test_malformed_media_has_sanitized_errors(tmp_path):
    p = tmp_path / "broken.mp4"
    p.write_text("not a movie")
    with pytest.raises(media.MediaError, match="could not read") as e:
        media.probe(p)
    assert str(tmp_path) not in str(e.value)


def fake_controller(root):
    return SimpleNamespace(dir=root, agent=SimpleNamespace(cfg={"model": "gpt-6.3-astra", "auth": "api_key",
                                                              "provider": "openai-responses"}))


def test_prepared_attachment_expands_to_timestamped_images(clip, tmp_path):
    c = fake_controller(tmp_path / "session")
    attached = workstation.prepare(c, {"name": "clip.mp4", "duration": 1, "frames": 3}, clip)
    parts = media.expand(c.dir, attached["text"], c.agent.cfg)
    assert len(parts) == 6 and parts[1]["type"] == "input_image"
    assert "data:image/jpeg;base64," in parts[1]["image_url"]
    assert attached["mode"] == "local" and attached["media"] is True
    assert "not transcription" in attached["text"]


def test_native_requires_explicit_api_opt_in_and_refuses_subscription(clip, tmp_path):
    c = fake_controller(tmp_path / "session")
    with pytest.raises(media.MediaError, match="Native media"):
        workstation.prepare(c, {"mode": "native"}, clip)
    c.agent.cfg.update(native_media=True, auth="chatgpt")
    with pytest.raises(media.MediaError, match="subscriptions"):
        workstation.prepare(c, {"mode": "native"}, clip)
    assert not c.dir.exists()


def test_client_video_metadata_and_read_contract_with_real_decoder(clip, tmp_path):
    c = fake_controller(tmp_path / "session")
    c.agent.cfg["native_media"] = True
    a = workstation.prepare(c, {"mode": "native"}, clip)
    part = media.expand(c.dir, a["text"], c.agent.cfg)[0]
    assert part == {"type": "input_video_reference", "execution": "client", "video_id": a["id"]}
    common = {"video_id": a["id"], "execution": "client", "call_id": "call1"}
    meta = media.video_result({**common, "type": "video_metadata_call"}, c.dir)
    assert meta["type"] == "video_metadata_call_output" and meta["output"]["has_audio"]
    call = {**common, "type": "video_read_call", "start_seconds": .25, "end_seconds": 1.25,
            "modalities": ["frames", "audio"], "frames": {"fps": 2, "size": {"width": 320, "height": 180}},
            "compression": .05}
    result = media.video_result(call, c.dir)
    assert result["type"] == "video_read_call_output" and result["status"] == "completed"
    assert [f["timestamp_seconds"] for f in result["output"]["frames"]] == [.25, .75]
    assert result["output"]["audio"]["audio_url"].startswith("data:audio/wav;base64,")
    assert call["compression"] == .05
    refused = media.video_result({**call, "frames": {"fps": 30}}, c.dir)
    assert isinstance(refused["output"], str) and str(tmp_path) not in refused["output"]


def test_responses_native_guard_and_dispatch():
    p = providers.Responses()
    item = {"role": "user", "content": [{"type": "input_video_reference", "execution": "client", "video_id": "x"}]}
    agent = SimpleNamespace(items=[item], tools=[], prompt="", meta={"session_id": "test"},
                            cfg={"model": "gpt-6.3-astra", "native_media": True})
    with pytest.raises(ValueError, match="ChatGPT plan"):
        p.body(agent, True)
    body = p.body(agent, False)
    assert body["tools"] == [{"type": "video_read", "execution": "client"}]
    assert body["store"] is False
    it = {"type": "video_metadata_call", "execution": "client", "call_id": "c", "video_id": "x"}
    kept, calls, text = p.digest({"output": [it]})
    assert kept == [it] and calls[0]["native_video"] == it and not text


def test_media_expands_at_agent_user_boundary(clip, tmp_path):
    c = fake_controller(tmp_path / "session")
    a = workstation.prepare(c, {"frames": 1, "duration": .5}, clip)
    agent = Agent(c.dir)
    parts = agent.user_parts(a["text"])
    assert parts[0]["type"] == "input_text" and parts[-1]["type"] == "input_image"


def test_range_stream_ticket_and_path_boundaries(clip, tmp_path):
    signed_in_store(auth.home())
    c = Client(tmp_path / "project")
    session.set_trust(c.hub.cwd, True)
    try:
        status, made = c.request("/api/sessions", {})
        assert status == 200
        sid = made["id"]
        path = f"/api/sessions/{sid}/media?path={clip}"
        req = urllib.request.Request(c.base + path, headers={"Authorization": f"Bearer {c.hub.token}",
                                                           "Range": "bytes=4-15"})
        with urllib.request.urlopen(req) as r:
            assert r.status == 206 and r.read() == clip.read_bytes()[4:16]
            assert r.headers["Accept-Ranges"] == "bytes" and r.headers["Content-Type"] == "video/mp4"
        status, ticket = c.request(f"/api/ticket?scope=/api/sessions/{sid}/")
        with urllib.request.urlopen(c.base + path + "&ticket=" + ticket["ticket"]) as r:
            assert r.status == 200 and len(r.read()) == clip.stat().st_size
        assert c.request(path, token=False)[0] == 403
        assert c.request(f"/api/sessions/{sid}/media?path=/etc/passwd")[0] == 404
        assert c.request(path, headers={"Range": "bytes=999999999-"})[0] == 416
        assert c.request(path, headers={"Range": "bytes=0-1,4-5"})[0] == 416
    finally:
        c.close()


def test_upload_prepare_endpoint(clip, tmp_path):
    signed_in_store(auth.home())
    c = Client(tmp_path / "project")
    session.set_trust(c.hub.cwd, True)
    try:
        _, made = c.request("/api/sessions", {})
        sid = made["id"]
        status, attached = c.request(f"/api/sessions/{sid}/media-prepare",
                                     {"name": "clip.mp4", "data": base64.b64encode(clip.read_bytes()).decode(),
                                      "duration": 1, "frames": 2})
        assert status == 200 and attached["summary"]["sampled_frames"] == 2
        status, preview = c.request(f"/api/sessions/{sid}/file-preview?path={attached['path']}")
        assert status == 200 and preview["kind"] == "video"
        assert c.request(f"/api/sessions/{sid}/media-prepare", {"name": "x.mp4", "data": "!"})[0] == 400
    finally:
        c.close()


def test_agent_executes_video_reads_and_replays_results_in_call_order(clip, tmp_path):
    from fakes import FakeResponses, say
    root = session.create(tmp_path, interactive=True, overrides={"model": "gpt-6.3-astra", "native_media": True,
                                                                 "auth": "api_key"}, web=True)
    c = fake_controller(root); c.agent.cfg["native_media"] = True
    attached = workstation.prepare(c, {"mode": "native"}, clip)
    call = {"type": "video_read_call", "execution": "client", "call_id": "read1", "id": "vr1",
            "video_id": attached["id"], "start_seconds": 0, "end_seconds": .5, "modalities": ["frames"],
            "frames": {"fps": 2, "size": {"width": 320, "height": 180}}, "compression": .05}
    srv = FakeResponses([[call], [say("Video reviewed.")]])
    try:
        agent = Agent(root); agent.cfg.update(api_base=srv.url, native_media=True, auth="none",
                                             model="gpt-6.3-astra", mid_turn_steering=False)
        agent.log_to_stderr = False
        status, reply = agent.submit(attached["text"])
        assert status == "replied" and reply == "Video reviewed."
        assert len(srv.requests) == 2
        replay = srv.requests[1]["input"]
        assert next(it for it in replay if it["type"] == "video_read_call")["compression"] == .05
        result = next(it for it in replay if it["type"] == "video_read_call_output")
        assert result["call_id"] == "read1" and len(result["output"]["frames"]) == 1
        assert not any(it["type"] == "function_call_output" for it in replay)
    finally:
        srv.close()


def test_forked_session_keeps_independent_media_sources(clip, tmp_path):
    root = session.create(tmp_path, interactive=True, web=True)
    c = fake_controller(root)
    a = workstation.prepare(c, {"frames": 2, "duration": 1}, clip)
    clone = session.fork(root)
    shutil.rmtree(root)
    parts = media.expand(clone, a["text"], {"provider": providers.RESPONSES})
    assert sum(p["type"] == "input_image" for p in parts) == 2


def test_native_calls_recover_after_interrupted_or_edited_transcript():
    p = providers.Responses()
    call = {"type": "video_read_call", "execution": "client", "call_id": "vr1", "compression": .05}
    items = [call, {"role": "user", "content": [{"type": "input_text", "text": "Continue"}]}]
    assert p.pair_calls(items, "Interrupted") == 1
    assert items[1] == {"type": "video_read_call_output", "execution": "client", "call_id": "vr1",
                        "status": "completed", "output": "Interrupted"}
    assert items[0]["compression"] == .05
    assert p.pair_calls(items, "Interrupted") == 0

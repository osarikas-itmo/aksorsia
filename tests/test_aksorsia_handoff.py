"""Official OAuth orchestration only. All credentials, services and resumed turns are fake."""
from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from aksorsia.accounts import Handoff
from freehand.runtime import auth


def setup(tmp_path):
    auth.Store().save({"active": "one", "accounts": {k: {"subject": k, "client_id": "client-" + k,
                     "access_token": "access-" + k, "refresh_token": "refresh-" + k, "plan_usage": True}
                     for k in ("one", "two", "three")}})
    calls = []
    hub = SimpleNamespace(busy=lambda: False, signin={})
    def signin(*, account_id):
        calls.append(account_id)
        hub.signin = {"url": "https://auth.openai.com/fake-test-only", "done": False, "error": None}
        return dict(hub.signin)
    hub.sign_in = signin
    c = SimpleNamespace(worker=None, dir=tmp_path / "s1", agent=SimpleNamespace(
        cfg={"provider": "openai-responses", "auth": "chatgpt"}, _chatgpt_account="one"),
        resumed=0, events=[], emit=lambda e: None)
    c.dir.mkdir(); (c.dir / "transcript.json").write_text("[]")
    def resume(): c.resumed += 1
    c.resume_after_limit = resume
    return Handoff(hub), c, calls


def wait_for(test, timeout=3):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        if test(): return
        time.sleep(.02)
    assert test()


def test_handoff_is_off_unless_explicitly_acknowledged(tmp_path):
    manager, c, calls = setup(tmp_path)
    manager.on_event(c, {"type": "turn_end", "status": "stopped_usage_limit"})
    assert not calls and not manager.config["enabled"]
    with pytest.raises(ValueError, match="acknowledge"):
        manager.configure({"enabled": True, "accounts": ["one", "two"]})
    with pytest.raises(ValueError, match="existing"):
        manager.configure({"enabled": True, "accounts": ["one", "bad"], "acknowledged": True})


def test_handoff_does_not_swap_tokens_and_waits_for_official_validation(tmp_path):
    manager, c, calls = setup(tmp_path)
    manager.configure({"enabled": True, "accounts": ["one", "two", "three"], "acknowledged": True})
    manager.on_event(c, {"type": "turn_end", "status": "stopped_usage_limit"})
    wait_for(lambda: manager.status()["state"]["phase"] == "authorizing")
    assert calls == ["two"] and c.resumed == 0
    assert auth.Store().load()["active"] == "one"  # never changed by the handoff manager
    data = auth.Store().load(); data["active"] = "two"; auth.Store().save(data)
    manager.hub.signin["done"] = True  # validated OAuth completion, not a local token substitution
    wait_for(lambda: c.resumed == 1)
    assert manager.config["blocked"] == ["one"]
    manager.config["blocked"] = ["one", "two", "three"]
    c.agent._chatgpt_account = "two"
    manager.on_event(c, {"type": "turn_end", "status": "stopped_usage_limit"})
    assert manager.status()["state"]["phase"] == "exhausted" and len(calls) == 1


@pytest.mark.parametrize("status", ["error", "stopped_refusal", "context_full", "interrupted", "replied"])
def test_transient_errors_auth_failures_and_refusals_do_not_handoff(tmp_path, status):
    manager, c, calls = setup(tmp_path)
    manager.configure({"enabled": True, "accounts": ["one", "two"], "acknowledged": True})
    manager.on_event(c, {"type": "turn_end", "status": status})
    assert not calls


def test_context_edit_or_cancellation_prevents_automatic_resume(tmp_path):
    manager, c, calls = setup(tmp_path)
    manager.configure({"enabled": True, "accounts": ["one", "two"], "acknowledged": True})
    manager.on_event(c, {"type": "turn_end", "status": "stopped_usage_limit"})
    wait_for(lambda: manager.status()["state"]["phase"] == "authorizing")
    (c.dir / "transcript.json").write_text('[{"new":"context"}]')
    data = auth.Store().load(); data["active"] = "two"; auth.Store().save(data); manager.hub.signin["done"] = True
    wait_for(lambda: manager.status()["state"]["phase"] == "paused")
    assert c.resumed == 0
    manager.configure({"enabled": False, "accounts": ["one", "two"]})
    assert not manager.pending()


def test_real_controller_resume_does_not_add_synthetic_user_message(tmp_path):
    import json
    from fakes import FakeResponses, say
    from freehand import server, session
    session.set_trust(tmp_path, True)
    srv = FakeResponses([[say("Continued the original task.")]])
    session.save_setting("api_base", srv.url)
    session.save_setting("auth", "none")
    session.save_setting("auto_titles", False)
    hub = server.Hub(tmp_path)
    try:
        c = hub.create(tmp_path)
        c.fresh = False
        original = {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Original task"}]}
        c.agent.items = [original]
        c.agent.save_transcript()
        c.agent.meta["status"] = "stopped_usage_limit"
        c.agent.save_meta()
        c.resume_after_limit(); c.worker.join(timeout=10)
        assert not c.busy
        assert any(e.get("type") == "turn_end" and e.get("status") == "replied" for e in c.buffer)
        users = [it for it in json.loads((c.dir / "transcript.json").read_text())["items"] if it.get("role") == "user"]
        assert users == [original]
        assert not c.messages()
        assert len(srv.requests) == 1
    finally:
        srv.close()


def test_handoff_preserves_official_selected_client_id_and_validates_completion(tmp_path, monkeypatch):
    from freehand import server
    from fakes import FakeAuth
    from test_auth import browser
    manager, c, calls = setup(tmp_path)
    fake = FakeAuth(); fake.client_id = "client-two"
    monkeypatch.setenv("FREEHAND_AUTH_BASE", fake.url)
    # The fake issuer's subject is user-1; each saved registration must match its actual identity.
    data = auth.Store().load(); data["accounts"]["two"]["subject"] = "user-1"; auth.Store().save(data)
    hub = server.Hub(tmp_path); manager.hub = hub
    manager.configure({"enabled": True, "accounts": ["one", "two"], "acknowledged": True})
    seen = {}
    try:
        manager.on_event(c, {"type": "turn_end", "status": "stopped_usage_limit"})
        wait_for(lambda: bool(hub.signin.get("url")))
        browser(fake, client_id=None, seen=seen)(hub.signin["url"])
        wait_for(lambda: c.resumed == 1)
        assert seen["client_id"] == "client-two" and "agent_name_hint" not in seen
        assert auth.Store().load()["active"] == "two"
    finally:
        fake.close()


def test_configuration_change_cannot_redirect_automatic_resume_to_a_paid_api(tmp_path):
    manager, c, calls = setup(tmp_path)
    manager.configure({"enabled": True, "accounts": ["one", "two"], "acknowledged": True})
    manager.on_event(c, {"type": "turn_end", "status": "stopped_usage_limit"})
    wait_for(lambda: manager.status()["state"]["phase"] == "authorizing")
    (c.dir / "config.json").write_text('{"auth":"api_key"}')
    data = auth.Store().load(); data["active"] = "two"; auth.Store().save(data); manager.hub.signin["done"] = True
    wait_for(lambda: manager.status()["state"]["phase"] == "paused")
    assert c.resumed == 0

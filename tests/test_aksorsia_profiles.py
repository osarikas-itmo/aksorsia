from __future__ import annotations

import json

import pytest

from aksorsia import workstation
from freehand.runtime import auth
from test_auth import browser
from fakes import FakeAuth
from test_server import Client


def test_profiles_never_expose_credentials(isolated_home):
    store = auth.Store()
    store.save({"active": "a", "accounts": {"a": {"email": "me@example.com", "client_id": "private-client",
                "access_token": "secret-access", "refresh_token": "secret-refresh", "id_token": "secret-id",
                "plan_usage": True}}})
    data = workstation.profiles()
    text = json.dumps(data)
    assert "secret" not in text and "private-client" not in text
    assert data["quota"] is None and data["accounts"][0]["active"]
    workstation.label_profile("a", "Studio")
    assert workstation.profiles()["accounts"][0]["label"] == "Studio"
    with pytest.raises(ValueError):
        workstation.label_profile("a", "bad\nlabel")


def test_same_subject_distinct_client_registrations_do_not_overwrite(monkeypatch):
    srv = FakeAuth()
    monkeypatch.setenv("FREEHAND_AUTH_BASE", srv.url)
    store = auth.Store()
    try:
        srv.client_id = "client-one"
        auth.login(store, port=0, open_browser=browser(srv, client_id="client-one"), notify=lambda s: None)
        srv.client_id = "client-two"
        auth.login(store, new_account=True, port=0, open_browser=browser(srv, client_id="client-two"),
                   notify=lambda s: None)
        data = store.load()
        assert len(data["accounts"]) == 2
        assert {a["client_id"] for a in data["accounts"].values()} == {"client-one", "client-two"}
        key = next(k for k, a in data["accounts"].items() if a["client_id"] == "client-one")
        seen = {}
        srv.client_id = "client-one"
        auth.login(store, account_id=key, port=0, open_browser=browser(srv, client_id=None, seen=seen),
                   notify=lambda s: None)
        assert seen["client_id"] == "client-one" and "agent_name_hint" not in seen
        assert store.load()["active"] == key
    finally:
        srv.close()


def test_failed_account_selection_does_not_change_active(monkeypatch):
    srv = FakeAuth()
    monkeypatch.setenv("FREEHAND_AUTH_BASE", srv.url)
    store = auth.Store()
    store.save({"active": "one", "accounts": {"one": {"subject": "user-1", "client_id": "c1"},
                                               "two": {"subject": "other-user", "client_id": "c2"}}})
    try:
        srv.client_id = "c2"
        with pytest.raises(auth.AuthError, match="different account"):
            auth.login(store, account_id="two", port=0, open_browser=browser(srv, client_id=None), notify=lambda s: None)
        assert store.load()["active"] == "one"
    finally:
        srv.close()


def test_profiles_and_resources_require_local_server_auth(tmp_path):
    c = Client(tmp_path)
    try:
        assert c.request("/api/aksorsia/profiles", token=False)[0] == 403
        status, data = c.request("/api/aksorsia/resources")
        assert status == 200 and data["limits"]["decoder_threads"] == 2
        assert "memory" in data and "note" in data
        assert c.request("/api/aksorsia/profiles", {"action": "select", "id": "missing"})[0] == 404
    finally:
        c.close()


def test_pinned_registration_does_not_follow_global_switch(isolated_home):
    import time
    store = auth.Store()
    store.save({"active": "one", "accounts": {
        "one": {"access_token": "access-one", "refresh_token": "r1", "expires_at": time.time() + 3600},
        "two": {"access_token": "access-two", "refresh_token": "r2", "expires_at": time.time() + 3600}}})
    pinned = auth.Store(account_id="one")
    data = store.load(); data["active"] = "two"; store.save(data)
    assert pinned.access_token() == "access-one" and store.access_token() == "access-two"


def test_profile_usage_is_local_and_honestly_scoped(isolated_home):
    store = auth.Store(); store.save({"active": "one", "accounts": {"one": {"email": "me@example.com"}}})
    p = isolated_home / "sessions" / "test" / ".state" / "meta.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"account_usage": {"one": {"input_tokens": 123, "output_tokens": 45, "model_calls": 2}}}))
    assert workstation.profiles()["accounts"][0]["local_usage"] == {
        "input_tokens": 123, "output_tokens": 45, "model_calls": 2}

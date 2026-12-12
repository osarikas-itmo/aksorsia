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


def test_accounts_and_active_swap_are_offline_and_private(monkeypatch, capsys):
    from aksorsia import profile_cli
    auth.Store().save({"active": "private-id", "accounts": {"private-id": {
        "email": "private@example.invalid", "client_id": "private-client", "label": "Studio",
        "plan_usage": True, "refresh_token": "private-refresh"}}})
    monkeypatch.setattr(auth, 'login', lambda *a, **k: pytest.fail('unexpected login'))
    assert profile_cli.main(['accounts']) == 0
    assert profile_cli.main(['swap', '1']) == 0
    text = capsys.readouterr().out
    assert 'Studio' in text and 'активен' in text and 'private' not in text
    assert profile_cli.main(['accounts', '--show-email']) == 0
    assert 'private@example.invalid' in capsys.readouterr().out
    with pytest.raises(SystemExit) as exc:
        profile_cli.main(['swap', '0'])
    assert exc.value.code == 2


@pytest.mark.parametrize('permission', [True, False])
def test_cli_swap_runs_oauth_without_using_model_or_printing_urls(monkeypatch, capsys, permission):
    from aksorsia import profile_cli
    srv = FakeAuth()
    try:
        store = auth.Store()
        store.save({'active': 'a', 'accounts': {'a': {'subject': 'a', 'client_id': 'other'},
                   'b': {'subject': 'user-1', 'client_id': srv.client_id, 'plan_usage': True,
                         'scopes': [auth.PLAN_SCOPE], 'email': 'hidden@example.invalid'}}})
        if not permission:
            srv.scope = 'openid profile email offline_access'
        seen = {}
        def visit(url):
            browser(srv, client_id=None, seen=seen)(url)
            return True
        monkeypatch.setattr(profile_cli.webbrowser, 'open', visit)
        # Only the test OAuth exchange uses loopback, never a real sign-in.
        original = auth.login
        def local_login(store, **kwargs):
            monkeypatch.setenv('FREEHAND_AUTH_BASE', srv.url)
            return original(store, port=0, **kwargs)
        monkeypatch.setattr(auth, 'login', local_login)
        assert profile_cli.main(['swap', '2']) == (0 if permission else 1)
        assert store.load()['active'] == ('b' if permission else 'a')
        assert seen['client_id'] == srv.client_id and 'agent_name_hint' not in seen
        result = capsys.readouterr()
        for secret in ('http:', 'hidden@', srv.client_id, 'refresh-', 'access-'):
            assert secret not in result.out + result.err
    finally:
        srv.close()


def test_accounts_reports_shared_email_without_merging_or_disclosing(capsys):
    from aksorsia import profile_cli
    auth.Store().save({'active': 'c', 'accounts': {'a': {'email': 'one@example.invalid'},
                       'b': {'email': 'two@example.invalid'}, 'c': {'email': 'Two@example.invalid'}}})
    assert profile_cli.main(['accounts']) == 0
    text = capsys.readouterr().out
    assert 'тот же email, что у №2' in text and '3. ChatGPT' in text and '@' not in text
    assert len(auth.Store().load()['accounts']) == 3


def test_aksorsia_plan_only_rejects_non_openai_address_before_login(monkeypatch, tmp_path):
    from freehand.runtime.agent import Agent
    monkeypatch.setenv('AKSORSIA_APP', '1')
    agent = Agent(tmp_path)
    agent.cfg.update(auth='chatgpt', api_base='https://example.invalid/v1')
    with pytest.raises(auth.NeedLogin, match='official OpenAI'):
        agent.credentials()
